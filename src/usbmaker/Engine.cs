// Cherrystone USB Maker: the parts that don't draw anything.
// Finds the release, downloads and checks the ISO, lists USB sticks, writes and verifies.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Management;
using System.Net;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Threading;
using System.Web.Script.Serialization;
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;

namespace Cherrystone
{
    class Release
    {
        public string Tag, Name, Url, Sha256, File;
        public long Size;
    }

    class Disk
    {
        public int Number;
        public string Model, MediaType;
        public long Size;
        public List<string> Letters = new List<string>();
        public List<string> Labels = new List<string>();
        public bool LooksLikeHardDrive { get { return Size > 1100L * 1000 * 1000 * 1000 || (MediaType ?? "").IndexOf("hard disk", StringComparison.OrdinalIgnoreCase) >= 0; } }
    }

    class UserCancelled : Exception { }

    static class Engine
    {
        const string Repo = "damonite-dev/cherrystone-os";

        // ---------- release ----------

        // The newest release (betas included) that has the ISO we want. Falls back to 0.4 beta if GitHub can't be asked.
        public static Release FindRelease(bool want64)
        {
            string file = want64 ? "cherrystone-x86_64.iso" : "cherrystone-x86.iso";
            try
            {
                var req = (HttpWebRequest)WebRequest.Create("https://api.github.com/repos/" + Repo + "/releases?per_page=10");
                req.UserAgent = "Cherrystone-USB-Maker";
                req.Accept = "application/vnd.github+json";
                req.Timeout = 15000;
                string json;
                using (var resp = req.GetResponse())
                using (var r = new StreamReader(resp.GetResponseStream())) json = r.ReadToEnd();
                var ser = new JavaScriptSerializer { MaxJsonLength = 16 * 1024 * 1024 };
                foreach (object o in (IEnumerable)ser.DeserializeObject(json))
                {
                    var rel = (Dictionary<string, object>)o;
                    if (rel.ContainsKey("draft") && true.Equals(rel["draft"])) continue;
                    foreach (object a in (IEnumerable)rel["assets"])
                    {
                        var asset = (Dictionary<string, object>)a;
                        if ((string)asset["name"] != file) continue;
                        string digest = asset.ContainsKey("digest") ? asset["digest"] as string : null;
                        return new Release
                        {
                            Tag = (string)rel["tag_name"],
                            Name = rel["name"] as string ?? (string)rel["tag_name"],
                            Url = (string)asset["browser_download_url"],
                            Size = Convert.ToInt64(asset["size"]),
                            Sha256 = digest != null && digest.StartsWith("sha256:") ? digest.Substring(7).ToLowerInvariant() : null,
                            File = file,
                        };
                    }
                }
            }
            catch (Exception) { }
            return new Release
            {
                Tag = "v0.4-beta", Name = "Cherrystone 0.4 beta", File = file,
                Url = "https://github.com/" + Repo + "/releases/download/v0.4-beta/" + file,
                Size = want64 ? 654311424L : 553648128L,
                Sha256 = want64 ? "9346ac2f302af8700a007ffd7eb62140f0d2f01dac42759a72265e156be3db17"
                                : "84f74a12977e9f7f6dfa6bb7c07388b33f5be92e4656b3476f9a8948e21d9981",
            };
        }

        public static string CacheDir
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Cherrystone USB Maker"); }
        }

        public static void ClearCache()
        {
            try { if (Directory.Exists(CacheDir)) Directory.Delete(CacheDir, true); } catch (Exception) { }
        }

        // ---------- download ----------

        // Downloads into the cache (resuming a broken download a few times), checks the SHA-256, returns the path.
        public static string Download(Release rel, Action<string, long, long> progress, Func<bool> cancelled)
        {
            Directory.CreateDirectory(CacheDir);
            string dest = Path.Combine(CacheDir, rel.File);
            string part = dest + ".part";

            if (File.Exists(dest) && new FileInfo(dest).Length == rel.Size)
            {
                if (HashOk(dest, rel, progress, cancelled)) return dest;
                File.Delete(dest);
            }

            int tries = 0;
            while (true)
            {
                if (cancelled()) throw new UserCancelled();
                long have = File.Exists(part) ? new FileInfo(part).Length : 0;
                if (have > rel.Size) { File.Delete(part); have = 0; }
                try
                {
                    if (have < rel.Size) Fetch(rel, part, have, progress, cancelled);
                    break;
                }
                catch (UserCancelled) { throw; }
                catch (Exception)
                {
                    if (++tries >= 6) throw new Exception("The download keeps stopping. Check the internet connection and try again.");
                    for (int i = 0; i < 5 * tries && !cancelled(); i++) Thread.Sleep(1000);
                }
            }

            if (new FileInfo(part).Length != rel.Size || !HashOk(part, rel, progress, cancelled))
            {
                File.Delete(part);
                throw new Exception("The download came out damaged. Try again.");
            }
            File.Move(part, dest);
            return dest;
        }

        static void Fetch(Release rel, string part, long have, Action<string, long, long> progress, Func<bool> cancelled)
        {
            var req = (HttpWebRequest)WebRequest.Create(rel.Url);
            req.UserAgent = "Cherrystone-USB-Maker";
            req.Timeout = 30000;
            req.ReadWriteTimeout = 60000;
            if (have > 0) req.AddRange(have);
            using (var resp = (HttpWebResponse)req.GetResponse())
            {
                if (have > 0 && resp.StatusCode != HttpStatusCode.PartialContent) have = 0;
                using (var src = resp.GetResponseStream())
                using (var dst = new FileStream(part, have > 0 ? FileMode.Append : FileMode.Create, FileAccess.Write))
                {
                    var buf = new byte[256 * 1024];
                    long done = have;
                    int n;
                    while ((n = src.Read(buf, 0, buf.Length)) > 0)
                    {
                        if (cancelled()) throw new UserCancelled();
                        dst.Write(buf, 0, n);
                        done += n;
                        progress("download", done, rel.Size);
                    }
                }
            }
        }

        static bool HashOk(string path, Release rel, Action<string, long, long> progress, Func<bool> cancelled)
        {
            if (rel.Sha256 == null) return true; // a release without a digest: the size check is all we have
            using (var sha = SHA256.Create())
            using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            {
                var buf = new byte[4 << 20];
                long done = 0, total = f.Length;
                int n;
                while ((n = f.Read(buf, 0, buf.Length)) > 0)
                {
                    if (cancelled()) throw new UserCancelled();
                    sha.TransformBlock(buf, 0, n, null, 0);
                    done += n;
                    progress("hash", done, total);
                }
                sha.TransformFinalBlock(buf, 0, 0);
                return BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant() == rel.Sha256;
            }
        }

        // ---------- disks ----------

        // USB disks that could be written: on the USB bus, with media in, not holding Windows or this program.
        public static string ListError;

        public static List<Disk> ListUsbDisks()
        {
            var list = new List<Disk>();
            string sys = (Environment.GetEnvironmentVariable("SystemDrive") ?? "C:").TrimEnd('\\').ToUpperInvariant();
            string self = Path.GetPathRoot(System.Windows.Forms.Application.ExecutablePath).TrimEnd('\\').ToUpperInvariant();
            try
            {
                using (var s = new ManagementObjectSearcher("SELECT DeviceID, Index, Model, Size, MediaType FROM Win32_DiskDrive"))
                foreach (ManagementObject d in s.Get())
                {
                    if (d["Index"] == null || d["Size"] == null) continue;
                    var disk = new Disk
                    {
                        Number = Convert.ToInt32(d["Index"]),
                        Model = CleanModel(d["Model"] as string),
                        MediaType = d["MediaType"] as string,
                    };
                    long len;
                    if (!IsUsb(disk.Number, out len)) continue;
                    if (len <= 0) len = Convert.ToInt64(d["Size"]);
                    disk.Size = len;
                    // Drive letters, so people recognise the stick (and so we skip the disk Windows is on).
                    // WMI sometimes answers "Not found" for a partition without a letter; that only costs us the letters.
                    string id = ((string)d["DeviceID"]).Replace("\\", "\\\\");
                    try
                    {
                        using (var ps = new ManagementObjectSearcher("ASSOCIATORS OF {Win32_DiskDrive.DeviceID='" + id + "'} WHERE AssocClass=Win32_DiskDriveToDiskPartition"))
                        foreach (ManagementObject p in ps.Get())
                        {
                            try
                            {
                                using (var ls = new ManagementObjectSearcher("ASSOCIATORS OF {Win32_DiskPartition.DeviceID='" + p["DeviceID"] + "'} WHERE AssocClass=Win32_LogicalDiskToPartition"))
                                foreach (ManagementObject l in ls.Get())
                                {
                                    disk.Letters.Add(((string)l["DeviceID"]).ToUpperInvariant());
                                    string label = l["VolumeName"] as string;
                                    if (!string.IsNullOrEmpty(label)) disk.Labels.Add(label);
                                }
                            }
                            catch (ManagementException) { }
                        }
                    }
                    catch (ManagementException) { }
                    if (disk.Letters.Contains(sys) || disk.Letters.Contains(self)) continue;
                    list.Add(disk);
                }
            }
            catch (Exception e) { ListError = e.ToString(); }
            list.Sort((a, b) => a.Number.CompareTo(b.Number));
            return list;
        }

        static string CleanModel(string m)
        {
            m = System.Text.RegularExpressions.Regex.Replace(m ?? "", @"\s+", " ").Trim();
            m = System.Text.RegularExpressions.Regex.Replace(m, @"(?i)\s*USB Device$", "");
            m = System.Text.RegularExpressions.Regex.Replace(m, @"(?i)^USB\s+(?=\S)", "");
            return m.Length > 0 ? m : "USB drive";
        }

        // Asks the disk itself which bus it's on (more reliable than WMI's InterfaceType), and how big it is.
        public static bool IsUsb(int number, out long length)
        {
            length = 0;
            // Read access is needed for the length; without admin rights only a no-access handle opens.
            var h = Native.CreateFile(@"\\.\PhysicalDrive" + number, Native.GENERIC_READ, Native.FILE_SHARE_READ | Native.FILE_SHARE_WRITE, IntPtr.Zero, Native.OPEN_EXISTING, 0, IntPtr.Zero);
            if (h.IsInvalid)
            {
                h.Dispose();
                h = Native.CreateFile(@"\\.\PhysicalDrive" + number, 0, Native.FILE_SHARE_READ | Native.FILE_SHARE_WRITE, IntPtr.Zero, Native.OPEN_EXISTING, 0, IntPtr.Zero);
            }
            using (h)
            {
                if (h.IsInvalid) return false;
                IntPtr q = Marshal.AllocHGlobal(12), o = Marshal.AllocHGlobal(1024);
                try
                {
                    for (int i = 0; i < 12; i++) Marshal.WriteByte(q, i, 0); // StorageDeviceProperty, PropertyStandardQuery
                    int got;
                    if (!Native.DeviceIoControl(h, Native.IOCTL_STORAGE_QUERY_PROPERTY, q, 12, o, 1024, out got, IntPtr.Zero) || got < 32) return false;
                    if (Marshal.ReadInt32(o, 28) != 7) return false; // BusTypeUsb
                    if (Native.DeviceIoControl(h, Native.IOCTL_DISK_GET_LENGTH_INFO, IntPtr.Zero, 0, o, 8, out got, IntPtr.Zero))
                        length = Marshal.ReadInt64(o);
                    return true;
                }
                finally { Marshal.FreeHGlobal(q); Marshal.FreeHGlobal(o); }
            }
        }

        // ---------- writing ----------

        // Writes the ISO to the start of the disk and reads it all back to compare.
        // testFile: write into a plain file instead (for trying the program out without a stick).
        public static void Write(string iso, Disk chosen, string testFile, Action<string, long, long> progress, Func<bool> cancelled)
        {
            var locks = new List<SafeFileHandle>();
            SafeFileHandle h = null;
            Native.SetThreadExecutionState(Native.ES_CONTINUOUS | Native.ES_SYSTEM_REQUIRED);
            try
            {
                if (testFile != null)
                {
                    h = Native.CreateFile(testFile, Native.GENERIC_READ | Native.GENERIC_WRITE, Native.FILE_SHARE_READ, IntPtr.Zero, Native.CREATE_ALWAYS, Native.FILE_FLAG_WRITE_THROUGH, IntPtr.Zero);
                    if (h.IsInvalid) throw new Exception("Couldn't create " + testFile + ".");
                }
                else
                {
                    // Make sure it's still the same stick, and still USB, right before touching it.
                    Disk now = ListUsbDisks().Find(d => d.Number == chosen.Number);
                    if (now == null || now.Size != chosen.Size || now.Model != chosen.Model)
                        throw new Exception("The USB stick changed. Go back and pick it again.");
                    if (now.Size < new FileInfo(iso).Length)
                        throw new Exception("This USB stick is too small.");

                    foreach (string letter in now.Letters)
                    {
                        var v = Native.CreateFile(@"\\.\" + letter, Native.GENERIC_READ | Native.GENERIC_WRITE, Native.FILE_SHARE_READ | Native.FILE_SHARE_WRITE, IntPtr.Zero, Native.OPEN_EXISTING, 0, IntPtr.Zero);
                        if (v.IsInvalid) continue;
                        locks.Add(v);
                        int got;
                        bool locked = false;
                        for (int i = 0; i < 20 && !locked; i++)
                        {
                            locked = Native.DeviceIoControl(v, Native.FSCTL_LOCK_VOLUME, IntPtr.Zero, 0, IntPtr.Zero, 0, out got, IntPtr.Zero);
                            if (!locked) Thread.Sleep(250);
                        }
                        if (!locked) throw new Exception("Something is using the USB stick (" + letter + "). Close any windows showing it, then try again.");
                        Native.DeviceIoControl(v, Native.FSCTL_DISMOUNT_VOLUME, IntPtr.Zero, 0, IntPtr.Zero, 0, out got, IntPtr.Zero);
                    }

                    h = Native.CreateFile(@"\\.\PhysicalDrive" + chosen.Number, Native.GENERIC_READ | Native.GENERIC_WRITE, Native.FILE_SHARE_READ | Native.FILE_SHARE_WRITE, IntPtr.Zero, Native.OPEN_EXISTING, Native.FILE_FLAG_WRITE_THROUGH, IntPtr.Zero);
                    if (h.IsInvalid) throw new Exception("Windows wouldn't let us write to the USB stick (error " + Marshal.GetLastWin32Error() + ").");
                    int r;
                    Native.DeviceIoControl(h, Native.IOCTL_DISK_DELETE_DRIVE_LAYOUT, IntPtr.Zero, 0, IntPtr.Zero, 0, out r, IntPtr.Zero);
                    Native.DeviceIoControl(h, Native.IOCTL_DISK_UPDATE_PROPERTIES, IntPtr.Zero, 0, IntPtr.Zero, 0, out r, IntPtr.Zero);

                    // Clear the last MiB, where a backup partition table from the stick's old life could confuse the computer.
                    long tail = (now.Size / (1 << 20) - 1) * (1 << 20);
                    if (tail > new FileInfo(iso).Length) WriteAt(h, tail, new byte[1 << 20], 1 << 20);
                }

                const int Chunk = 4 << 20;
                var buf = new byte[Chunk];
                var back = new byte[Chunk];
                using (var f = new FileStream(iso, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
                {
                    long total = f.Length, done = 0;
                    Seek(h, 0);
                    while (done < total)
                    {
                        if (cancelled()) throw new UserCancelled();
                        int n = ReadFull(f, buf, Chunk);
                        int padded = (n + 511) / 512 * 512;
                        if (padded > n) Array.Clear(buf, n, padded - n);
                        int w;
                        if (!Native.WriteFile(h, buf, padded, out w, IntPtr.Zero) || w != padded)
                            throw new Exception("Writing to the USB stick failed (error " + Marshal.GetLastWin32Error() + "). The stick may be faulty, or was unplugged.");
                        done += n;
                        progress("write", done, total);
                    }
                    Native.FlushFileBuffers(h);

                    f.Position = 0; done = 0;
                    Seek(h, 0);
                    while (done < total)
                    {
                        if (cancelled()) throw new UserCancelled();
                        int n = ReadFull(f, buf, Chunk);
                        int padded = (n + 511) / 512 * 512;
                        int got;
                        if (!Native.ReadFile(h, back, padded, out got, IntPtr.Zero) || got < n)
                            throw new Exception("Reading the USB stick back failed (error " + Marshal.GetLastWin32Error() + ").");
                        for (int i = 0; i < n; i++)
                            if (buf[i] != back[i]) throw new Exception("The USB stick didn't keep what was written to it. Try a different stick.");
                        done += n;
                        progress("verify", done, total);
                    }
                }
                if (testFile == null)
                {
                    int r;
                    Native.DeviceIoControl(h, Native.IOCTL_DISK_UPDATE_PROPERTIES, IntPtr.Zero, 0, IntPtr.Zero, 0, out r, IntPtr.Zero);
                }
            }
            finally
            {
                if (h != null) h.Dispose();
                foreach (var v in locks) v.Dispose();
                Native.SetThreadExecutionState(Native.ES_CONTINUOUS);
            }
        }

        static int ReadFull(Stream s, byte[] buf, int want)
        {
            int n = 0, r;
            while (n < want && (r = s.Read(buf, n, want - n)) > 0) n += r;
            return n;
        }

        static void Seek(SafeFileHandle h, long pos)
        {
            long np;
            if (!Native.SetFilePointerEx(h, pos, out np, 0)) throw new Exception("Couldn't reach the start of the USB stick.");
        }

        static void WriteAt(SafeFileHandle h, long pos, byte[] buf, int n)
        {
            Seek(h, pos);
            int w;
            Native.WriteFile(h, buf, n, out w, IntPtr.Zero);
        }

        // ---------- starting from the stick ----------

        public static bool IsUefi
        {
            get { try { uint t; return Native.GetFirmwareType(out t) && t == 2; } catch (Exception) { return false; } }
        }

        public static bool SecureBootOn
        {
            get
            {
                try
                {
                    using (var k = Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\SecureBoot\State"))
                        return k != null && Convert.ToInt32(k.GetValue("UEFISecureBootEnabled", 0)) == 1;
                }
                catch (Exception) { return false; }
            }
        }

        static ManagementObject SystemVolume()
        {
            string sys = (Environment.GetEnvironmentVariable("SystemDrive") ?? "C:").TrimEnd('\\');
            var scope = new ManagementScope(@"root\CIMV2\Security\MicrosoftVolumeEncryption");
            using (var s = new ManagementObjectSearcher(scope, new ObjectQuery("SELECT * FROM Win32_EncryptableVolume WHERE DriveLetter='" + sys + "'")))
                foreach (ManagementObject v in s.Get()) return v;
            return null;
        }

        public static bool BitLockerOn
        {
            get
            {
                try
                {
                    var v = SystemVolume();
                    return v != null && Convert.ToInt32(v["ProtectionStatus"]) == 1;
                }
                catch (Exception) { return false; }
            }
        }

        // Pauses BitLocker for a few restarts, so changing Secure Boot doesn't make Windows ask for the recovery key.
        public static bool PauseBitLocker()
        {
            try
            {
                var v = SystemVolume();
                if (v == null) return false;
                var p = v.GetMethodParameters("DisableKeyProtectors");
                p["DisableCount"] = 3u;
                var res = v.InvokeMethod("DisableKeyProtectors", p, null);
                return Convert.ToUInt32(res["ReturnValue"]) == 0;
            }
            catch (Exception) { return false; }
        }

        // "/o": the blue "Choose an option" screen, where "Use a device" starts from the stick.
        // "/fw": straight into the computer's setup screen (UEFI only).
        public static void Restart(string how)
        {
            Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "shutdown.exe"), "/r " + how + " /t 0")
            { UseShellExecute = false, CreateNoWindow = true });
        }
    }

    static class Native
    {
        public const uint GENERIC_READ = 0x80000000, GENERIC_WRITE = 0x40000000;
        public const uint FILE_SHARE_READ = 1, FILE_SHARE_WRITE = 2;
        public const uint CREATE_ALWAYS = 2, OPEN_EXISTING = 3;
        public const uint FILE_FLAG_WRITE_THROUGH = 0x80000000;
        public const uint FSCTL_LOCK_VOLUME = 0x00090018, FSCTL_DISMOUNT_VOLUME = 0x00090020;
        public const uint IOCTL_DISK_DELETE_DRIVE_LAYOUT = 0x0007C100, IOCTL_DISK_UPDATE_PROPERTIES = 0x00070140;
        public const uint IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C, IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400;
        public const uint ES_CONTINUOUS = 0x80000000, ES_SYSTEM_REQUIRED = 1;

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        public static extern SafeFileHandle CreateFile(string name, uint access, uint share, IntPtr sa, uint disposition, uint flags, IntPtr template);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool DeviceIoControl(SafeFileHandle h, uint code, IntPtr inBuf, int inSize, IntPtr outBuf, int outSize, out int returned, IntPtr overlapped);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool WriteFile(SafeFileHandle h, byte[] buf, int n, out int written, IntPtr overlapped);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool ReadFile(SafeFileHandle h, byte[] buf, int n, out int read, IntPtr overlapped);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool SetFilePointerEx(SafeFileHandle h, long distance, out long newPos, uint method);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool FlushFileBuffers(SafeFileHandle h);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool GetFirmwareType(out uint type);
        [DllImport("kernel32.dll")]
        public static extern uint SetThreadExecutionState(uint flags);
    }
}
