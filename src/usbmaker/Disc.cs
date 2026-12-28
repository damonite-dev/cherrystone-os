// Cherrystone USB Maker: DVDs. Finds disc drives, says what's in them, and burns the ISO.
// Windows does the burning itself (IMAPI2, in Windows 7 and later), so there's nothing to bundle.
using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;

namespace Cherrystone
{
    static class Burner
    {
        // IMAPI_MEDIA_PHYSICAL_TYPE, in order. The ones that can be used again are in Rewritable.
        static readonly string[] MediaNames = { "Disc", "CD", "CD-R", "CD-RW", "DVD", "DVD-RAM", "DVD+R", "DVD+RW", "DVD+R DL",
            "DVD-R", "DVD-RW", "DVD-R DL", "Disc", "DVD+RW DL", "HD DVD", "HD DVD-R", "HD DVD-RAM", "Blu-ray", "BD-R", "BD-RE" };
        static readonly int[] Rewritable = { 3, 5, 7, 10, 13, 16, 19 };
        static readonly int[] WriteOnce = { 2, 6, 8, 9, 11, 15, 18 };
        const int CdRw = 3, DvdRw = 10;

        // IMAPI_FORMAT2_DATA_MEDIA_STATE
        const int StateOverwrite = 1, StateBlank = 2, StateDamaged = 0x400, StateWriteProtected = 0x2000;

        const uint Cancelled = 0xC0AA0002, NeedsDrive = 0xC0AA0003, VerifyFailed = 0xC0AA0007, NoDisc = 0xC0AA0202,
            UpsideDown = 0xC0AA0204, BecomingReady = 0xC0AA0205, WriteProtected = 0xC0AA0209, Locked = 0xC0AA0210, TooSlow = 0xC0AA0300;

        // A drive must not be asked about its disc while it's burning one.
        static readonly object Gate = new object();

        static dynamic New(string progId)
        {
            return Activator.CreateInstance(Type.GetTypeFromProgID(progId, true));
        }

        // ---------- drives ----------

        public static List<Disk> ListDrives()
        {
            var list = new List<Disk>();
            lock (Gate)
            {
                try
                {
                    dynamic master = New("IMAPI2.MsftDiscMaster2");
                    int count = master.Count;
                    for (int i = 0; i < count; i++)
                    {
                        try { list.Add(Look((string)master[i])); }
                        catch (Exception e) { Engine.Log("disc drive " + i + ": " + e.Message); }
                    }
                }
                catch (Exception) { } // no disc drive, or a Windows without disc burning
            }
            return list;
        }

        static Disk Look(string id)
        {
            dynamic drive = New("IMAPI2.MsftDiscRecorder2");
            drive.InitializeDiscRecorder(id);
            var d = new Disk { Number = -1, DriveId = id, Model = "DVD drive" };
            foreach (object p in (Array)drive.VolumePathNames) d.Letters.Add(((string)p).TrimEnd('\\').ToUpperInvariant());
            if (d.Letters.Count > 0) d.Model += " (" + d.Letters[0] + ")";
            d.Letters.Clear(); // already in the name

            dynamic writer = New("IMAPI2.MsftDiscFormat2Data");
            if (!(bool)writer.IsRecorderSupported(drive))
            {
                d.Problem = "This drive can only read discs, not make them.";
                return d;
            }
            writer.Recorder = drive;
            int type;
            try { type = (int)writer.CurrentPhysicalMediaType; }
            catch (COMException e)
            {
                uint err = (uint)e.ErrorCode;
                d.Problem = err == BecomingReady ? "Reading the disc..."
                    : err == UpsideDown ? "The disc is upside down."
                    : err == NoDisc ? "Empty. Put a blank DVD in."
                    : "Can't read this disc. Put a blank DVD in.";
                return d;
            }
            d.Media = type >= 0 && type < MediaNames.Length ? MediaNames[type] : "Disc";
            d.Reusable = Array.IndexOf(Rewritable, type) >= 0;
            if (!d.Reusable && Array.IndexOf(WriteOnce, type) < 0)
            {
                d.Problem = "This disc can't be written to. Put a blank DVD in.";
                return d;
            }
            int state = 0;
            try { state = (int)writer.CurrentMediaStatus; } catch (COMException) { }
            bool blank = (state & StateBlank) != 0;
            d.HasStuff = !blank;
            if ((state & StateWriteProtected) != 0 && d.Reusable && (state & StateOverwrite) != 0) d.Problem = "This disc is write-protected.";
            else if (!blank && !d.Reusable) d.Problem = "This disc already has something on it. Put a blank DVD in.";
            else if ((state & StateDamaged) != 0 && !d.Reusable) d.Problem = "This disc is damaged. Try another one.";
            // Some used discs don't say how big they are until they're erased. Burn checks again.
            try { d.Size = Convert.ToInt64(writer.TotalSectorsOnMedia) * 2048; } catch (COMException) { }
            return d;
        }

        // ---------- burning ----------

        // Burns the ISO, then has Windows read the whole disc back and compare it.
        // progress gets "erase", "prepare", "write", "finish" or "verify"; a total of 0 means there's no telling how far it is.
        public static void Burn(string iso, Disk chosen, Action<string, long, long> progress, Func<bool> cancelled)
        {
            Native.SetThreadExecutionState(Native.ES_CONTINUOUS | Native.ES_SYSTEM_REQUIRED);
            try
            {
                lock (Gate)
                {
                    // Make sure it's still the same disc right before touching it.
                    Disk now = Look(chosen.DriveId);
                    Engine.Log("--- burning " + Path.GetFileName(iso) + " in " + now.Model + ": " + now.Media + ", " + (now.Size >> 20) + " MB"
                        + (now.HasStuff ? ", not blank" : "") + (now.Problem != null ? ", " + now.Problem : ""));
                    if (now.Problem != null || now.Media != chosen.Media || now.HasStuff != chosen.HasStuff)
                        throw new Exception("The disc in the drive changed. Go back and pick it again.");
                    if (cancelled()) throw new UserCancelled();
                    BurnNow(iso, chosen, progress, cancelled);
                    Engine.Log("burned and checked");
                }
            }
            catch (COMException e)
            {
                uint err = (uint)e.ErrorCode;
                Engine.Log("burning: error 0x" + err.ToString("X8") + " " + e.Message);
                if (err == Cancelled) throw new UserCancelled();
                throw new Exception(Explain(err));
            }
            finally { Native.SetThreadExecutionState(Native.ES_CONTINUOUS); }
        }

        static string Explain(uint err)
        {
            if (err == VerifyFailed) return "The disc didn't come out right. Try another disc, a different brand if you have one.";
            if (err == NoDisc) return "There's no disc in the drive.";
            if (err == WriteProtected) return "The disc is write-protected.";
            if (err == Locked) return "Another program is using the disc drive. Close it, then try again.";
            if (err == TooSlow) return "The computer couldn't keep up with the disc. Close other programs, then try again with a new disc.";
            return "Burning the disc failed (error 0x" + err.ToString("X8") + "). Try another disc.";
        }

        static void BurnNow(string iso, Disk chosen, Action<string, long, long> progress, Func<bool> cancelled)
        {
            dynamic drive = New("IMAPI2.MsftDiscRecorder2");
            drive.InitializeDiscRecorder(chosen.DriveId);
            dynamic writer = New("IMAPI2.MsftDiscFormat2Data");
            writer.Recorder = drive;
            writer.ClientName = "Cherrystone USB Maker";

            if (chosen.HasStuff)
            {
                int type = (int)writer.CurrentPhysicalMediaType, state = 0;
                try { state = (int)writer.CurrentMediaStatus; } catch (COMException) { }
                // CD-RW and most DVD-RW have to be erased first. The other kinds are just written over.
                if (type == CdRw || (type == DvdRw && (state & StateOverwrite) == 0))
                {
                    progress("erase", 0, 0);
                    dynamic eraser = New("IMAPI2.MsftDiscFormat2Erase");
                    eraser.Recorder = drive;
                    eraser.ClientName = "Cherrystone USB Maker";
                    eraser.FullErase = false;
                    eraser.EraseMedia();
                    Engine.Log("erased");
                    writer = New("IMAPI2.MsftDiscFormat2Data");
                    writer.Recorder = drive;
                    writer.ClientName = "Cherrystone USB Maker";
                }
                else writer.ForceOverwrite = true;
            }
            if (cancelled()) throw new UserCancelled();

            long size = new FileInfo(iso).Length;
            if (Convert.ToInt64(writer.TotalSectorsOnMedia) * 2048 < size)
                throw new Exception("This disc is too small for Cherrystone. Use a DVD.");
            writer.ForceMediaToBeClosed = true; // finished discs start on more computers
            ((IBurnVerification)writer).BurnVerificationLevel = 2; // read all of it back

            progress("prepare", 0, 0);
            IStream data = Open(iso);
            try
            {
                using (new Listener((object)writer, new BurnEvents(size, progress, cancelled)))
                    writer.Write(data);
            }
            finally { Marshal.ReleaseComObject(data); }
        }

        static IStream Open(string iso)
        {
            IStream s;
            int hr = SHCreateStreamOnFileEx(iso, 0x20 /* read, others may read too */, 0, false, IntPtr.Zero, out s);
            if (hr != 0) Marshal.ThrowExceptionForHR(hr);
            return s;
        }

        [DllImport("shlwapi.dll", CharSet = CharSet.Unicode)]
        static extern int SHCreateStreamOnFileEx(string file, uint mode, uint attributes, bool create, IntPtr template, out IStream stream);

        // Hooks the events up to Windows' burner for as long as it's not disposed.
        class Listener : IDisposable
        {
            readonly IConnectionPoint point;
            readonly int cookie;
            public Listener(object writer, BurnEvents events)
            {
                Guid id = typeof(DDiscFormat2DataEvents).GUID;
                ((IConnectionPointContainer)writer).FindConnectionPoint(ref id, out point);
                point.Advise(events, out cookie);
            }
            public void Dispose() { point.Unadvise(cookie); }
        }

        // ---------- checking ----------

        // For --disc-check: what Windows says about the drives, and whether every part of its burner that we
        // use is there. Never writes to a disc: the last line tries to burn without a drive, which has to fail.
        public static string Check(out bool ok)
        {
            var s = new StringBuilder();
            ok = false;
            string tmp = Path.GetTempFileName();
            try
            {
                foreach (Disk d in ListDrives())
                    s.AppendLine(d.Model + ": " + (d.Media ?? "no disc") + ", " + d.Size + " bytes, " + (d.HasStuff ? "used" : "blank") + ", " + (d.Problem ?? "ready"));
                dynamic writer = New("IMAPI2.MsftDiscFormat2Data");
                writer.ClientName = "Cherrystone USB Maker";
                writer.ForceMediaToBeClosed = true;
                writer.ForceOverwrite = true;
                var v = (IBurnVerification)writer;
                v.BurnVerificationLevel = 2;
                s.AppendLine("verification level: " + v.BurnVerificationLevel);
                dynamic eraser = New("IMAPI2.MsftDiscFormat2Erase");
                eraser.ClientName = "Cherrystone USB Maker";
                eraser.FullErase = false;
                File.WriteAllBytes(tmp, new byte[1 << 20]);
                IStream data = Open(tmp);
                try
                {
                    using (new Listener((object)writer, new BurnEvents(1 << 20, delegate { }, () => false)))
                    {
                        s.AppendLine("events: connected");
                        writer.Write(data);
                    }
                }
                catch (COMException e)
                {
                    ok = (uint)e.ErrorCode == NeedsDrive && v.BurnVerificationLevel == 2;
                    s.AppendLine("burning without a drive: 0x" + e.ErrorCode.ToString("X8") + (ok ? " (as it should be)" : " " + e.Message));
                }
                finally { Marshal.ReleaseComObject(data); }
            }
            catch (Exception e) { s.AppendLine(e.ToString()); }
            finally { File.Delete(tmp); }
            return s.ToString();
        }
    }

    // ---------- the parts of IMAPI2 that need an exact interface ----------

    [ComImport, Guid("D2FFD834-958B-426D-8470-2A13879C6A91"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IBurnVerification
    {
        int BurnVerificationLevel { set; get; }
    }

    [ComImport, Guid("2735413C-7F64-5B0F-8F00-5D77AFBE261E"), InterfaceType(ComInterfaceType.InterfaceIsDual)]
    public interface DDiscFormat2DataEvents
    {
        [DispId(0x200)]
        void Update([MarshalAs(UnmanagedType.IDispatch)] object writer, [MarshalAs(UnmanagedType.IDispatch)] object args);
    }

    [ComVisible(true), ClassInterface(ClassInterfaceType.None)]
    public class BurnEvents : DDiscFormat2DataEvents
    {
        readonly long size;
        readonly Action<string, long, long> progress;
        readonly Func<bool> cancelled;
        bool stopped;

        public BurnEvents(long size, Action<string, long, long> progress, Func<bool> cancelled)
        {
            this.size = size; this.progress = progress; this.cancelled = cancelled;
        }

        public void Update(object writer, object args)
        {
            try
            {
                if (cancelled() && !stopped) { stopped = true; ((dynamic)writer).CancelWrite(); return; }
                dynamic a = args;
                int action = (int)a.CurrentAction; // IMAPI_FORMAT2_DATA_WRITE_ACTION
                if (action < 4) progress("prepare", 0, 0);
                else if (action == 4)
                {
                    long done = (Convert.ToInt64(a.LastWrittenLba) - Convert.ToInt64(a.StartLba)) * 2048;
                    progress("write", Math.Max(0, Math.Min(size, done)), size);
                }
                else if (action == 7) progress("verify", 0, 0);
                else if (action == 5) progress("finish", 0, 0);
            }
            catch (Exception e) { Engine.Log("burn progress: " + e.Message); } // never let a progress bar ruin a disc
        }
    }
}
