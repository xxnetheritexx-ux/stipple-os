using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using Microsoft.Win32;

namespace Stipple
{
    /// <summary>The PC that this program runs on.</summary>
    sealed class RealPc : Pc
    {
        const string Global = "{8be4df61-93ca-11d2-aa0d-00e098032b8c}", Security = "{d719b2cb-3d3a-4596-a3bc-dad00e67656f}", Key = @"SOFTWARE\Stipple\Setup", Gone = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\Stipple";
        public static string Home { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Stipple"); } }
        static string Program { get { return Path.Combine(Home, "StippleSetup.exe"); } }
        static string Shortcut { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms), "Stipple.lnk"); } }
        public static string LogFile { get { return Path.Combine(Home, "setup.log"); } }

        // ---- PowerShell

        public override void Script(string name, string plan, Action<string> line)
        {
            var text = name == "look" ? Own.Text("look.ps1") : Work.Wrap(Own.Text("common.ps1"), Own.Text(name + ".ps1")); var root = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0");
            // a plain file that anybody can read, in a folder of its own that only administrators can change
            var folder = Closed(Path.Combine(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "Temp"), "Stipple-" + Guid.NewGuid().ToString("N"))); var file = Path.Combine(folder, name + ".ps1");
            try { File.WriteAllText(file, text, new UTF8Encoding(true)); Run(name, file, root, plan, line); } finally { try { Directory.Delete(folder, true); } catch (IOException) { } }
        }

        void Run(string name, string file, string root, string plan, Action<string> line)
        {
            var info = new ProcessStartInfo(Path.Combine(root, "powershell.exe"), "-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -OutputFormat Text -File \"" + file + "\"")
            { UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = new UTF8Encoding(false), WorkingDirectory = Environment.SystemDirectory };
            info.EnvironmentVariables["STIPPLE_PLAN"] = plan; info.EnvironmentVariables["PSModulePath"] = Path.Combine(root, "Modules");                  // only Windows' own commands, whatever else is installed
            var errors = new StringBuilder(); var last = "";
            using (var p = new Process { StartInfo = info })
            {
                p.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (errors) errors.AppendLine(e.Data); };
                p.Start(); p.StandardInput.Close(); p.BeginErrorReadLine();
                for (string said; (said = p.StandardOutput.ReadLine()) != null;) if (said.StartsWith("{")) { last = said; if (name != "look") Log(name + ": " + said); line(said); }
                p.WaitForExit();
                if (p.ExitCode == 0 && last != "") return;
                Log(name + " ended with " + p.ExitCode + ": " + errors); throw new Trouble("Windows could not finish a step (" + name + "). " + errors.ToString().Split('\n')[0].Trim());
            }
        }

        // ---- the firmware's list

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern uint GetFirmwareEnvironmentVariableExW(string name, string space, byte[] data, uint size, out uint kind);
        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool SetFirmwareEnvironmentVariableExW(string name, string space, byte[] data, uint size, uint kind);
        [DllImport("kernel32.dll", SetLastError = true)] static extern bool GetFirmwareType(out uint type);
        [DllImport("advapi32.dll", SetLastError = true)] static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
        [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool LookupPrivilegeValueW(string system, string name, out long id);
        [StructLayout(LayoutKind.Sequential, Pack = 1)] struct Privilege { public uint Count; public long Id; public uint State; }
        [DllImport("advapi32.dll", SetLastError = true)] static extern bool AdjustTokenPrivileges(IntPtr token, bool none, ref Privilege wanted, uint size, IntPtr before, IntPtr needed);
        [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);

        static bool allowed;
        static void Allow()
        {
            if (allowed) return; IntPtr token; var p = new Privilege { Count = 1, State = 2 };
            if (!OpenProcessToken(GetCurrentProcess(), 0x28, out token)) throw new Win32Exception();
            try { if (!LookupPrivilegeValueW(null, "SeSystemEnvironmentPrivilege", out p.Id) || !AdjustTokenPrivileges(token, false, ref p, 0, IntPtr.Zero, IntPtr.Zero) || Marshal.GetLastWin32Error() != 0) throw new Trouble("Windows does not let this program change how the PC starts. Start it as an administrator."); }
            finally { CloseHandle(token); }
            allowed = true;
        }

        static byte[] Read(string name, string space)
        {
            Allow(); var data = new byte[4096];
            for (;;)
            {
                uint kind; var size = GetFirmwareEnvironmentVariableExW(name, space, data, (uint)data.Length, out kind); var error = Marshal.GetLastWin32Error();
                if (size > 0) return data.Take((int)size).ToArray();
                if (error == 122 && data.Length < 1 << 20) { data = new byte[data.Length * 4]; continue; }                    // more room, please
                if (error == 203 || error == 1168 || error == 2 || error == 0) return null;                                    // not there
                throw new Trouble("The PC's list of systems can't be read. " + new Win32Exception(error).Message);
            }
        }

        public override byte[] Get(string variable) { return Read(variable, Global); }
        public override void Set(string variable, byte[] value)
        {
            Allow(); if (value == null && Get(variable) == null) return; Log("firmware " + variable + (value == null ? " removed" : " = " + BitConverter.ToString(value).Replace("-", "")));
            if (!SetFirmwareEnvironmentVariableExW(variable, Global, value ?? new byte[0], value == null ? 0 : (uint)value.Length, 7)) throw new Trouble("The PC does not let its list of systems be changed. " + new Win32Exception(Marshal.GetLastWin32Error()).Message);
        }

        public static bool Uefi { get { uint type; return GetFirmwareType(out type) && type == 2; } }
        /// <summary>Secure Boot knows the key that Linux' start files are signed with. Some PCs only let Windows through.</summary>
        public static bool Accepts
        {
            get
            {
                try { var known = Read("db", Security); var wanted = Encoding.ASCII.GetBytes("Microsoft Corporation UEFI CA 2011"); if (known == null) return true; for (var i = 0; i + wanted.Length <= known.Length; i++) { var n = 0; while (n < wanted.Length && known[i + n] == wanted[n]) n++; if (n == wanted.Length) return true; } return false; }
                catch (Trouble) { return true; }
            }
        }

        // ---- Windows' start partition

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr security, uint how, uint flags, IntPtr template);
        [DllImport("kernel32.dll", SetLastError = true)] static extern bool DeviceIoControl(IntPtr handle, uint what, IntPtr input, uint inputSize, byte[] output, uint outputSize, out uint got, IntPtr overlapped);
        string mounted; static readonly object one = new object();

        static int Run(string program, string words) { using (var p = Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, program), words) { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Environment.SystemDirectory })) { p.WaitForExit(); return p.ExitCode; } }

        public override Efi Open()
        {
            var used = DriveInfo.GetDrives().Select(d => char.ToUpperInvariant(d.Name[0])).ToList(); var letter = "SZYXWVUTRQPONMLKJIHGFE".First(c => !used.Contains(c)) + ":";
            if (Run("mountvol.exe", letter + " /S") != 0) throw new Trouble("Windows' start partition can't be opened."); mounted = letter;
            var handle = CreateFileW(@"\\.\" + letter, 0, 3, IntPtr.Zero, 3, 0, IntPtr.Zero); if (handle == new IntPtr(-1)) { Close(); throw new Trouble("Windows' start partition can't be read."); }
            try
            {
                byte[] part = new byte[256], disk = new byte[64]; uint got;
                if (!DeviceIoControl(handle, 0x70048, IntPtr.Zero, 0, part, 256, out got, IntPtr.Zero) || !DeviceIoControl(handle, 0x70000, IntPtr.Zero, 0, disk, 64, out got, IntPtr.Zero)) throw new Trouble("Windows' start partition can't be read.");
                var type = new Guid(part.Skip(32).Take(16).ToArray()); if (BitConverter.ToInt32(part, 0) != 1 || type != new Guid(Think.Efi)) throw new Trouble("Windows' start partition has an unknown kind.");
                return new Efi { Folder = letter, Offset = BitConverter.ToInt64(part, 8), Size = BitConverter.ToInt64(part, 16), Number = BitConverter.ToInt32(part, 24), Id = new Guid(part.Skip(48).Take(16).ToArray()), Sector = Math.Max(512, BitConverter.ToInt32(disk, 20)) };
            }
            catch { CloseHandle(handle); handle = IntPtr.Zero; Close(); throw; }
            finally { if (handle != IntPtr.Zero) CloseHandle(handle); }
        }

        public override void Close() { if (mounted != null) Run("mountvol.exe", mounted + " /D"); mounted = null; }
        public override string Drive(string letter) { return letter + @":\"; }
        public override string Volume(string guid) { return @"\\?\Volume{" + guid.Trim('{', '}') + @"}\"; }

        // ---- notes, log, restart

        static RegistryKey Machine { get { return RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64); } }
        public override string Notes
        {
            get { using (var all = Machine) using (var key = all.OpenSubKey(Key)) return key == null ? null : key.GetValue("notes") as string; }
            set { using (var all = Machine) if (value == null) all.DeleteSubKeyTree(Key, false); else using (var key = all.CreateSubKey(Key)) { key.SetValue("notes", value); key.Flush(); } }
        }

        public override void Log(string text)
        {
            try { lock (one) { Directory.CreateDirectory(Home); File.AppendAllText(LogFile, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + text + Environment.NewLine); } } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { }
        }

        public override void Restart() { if (Run("shutdown.exe", "/r /t 0") != 0) throw new Trouble("Windows did not restart. Restart it yourself: the next start goes the new way."); }

        /// <summary>A folder that only administrators can write to, so that nobody swaps the installer's files on the way.</summary>
        public static string Closed(string folder)
        {
            var rules = new DirectorySecurity(); Ours(rules, InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit);
            if (!Directory.Exists(folder)) { Directory.CreateDirectory(folder, rules); return folder; }
            // it is there from the last time, or somebody else made it
            if ((File.GetAttributes(folder) & FileAttributes.ReparsePoint) != 0) throw new Trouble("The folder " + folder + " only points to another place. Delete it, and try again.");
            Directory.SetAccessControl(folder, rules);
            foreach (var file in Directory.GetFiles(folder)) { var rule = new FileSecurity(); Ours(rule, InheritanceFlags.None); File.SetAccessControl(file, rule); }
            return folder;
        }

        /// <summary>It belongs to the administrators, and nobody else gets in.</summary>
        static void Ours(FileSystemSecurity rules, InheritanceFlags pass)
        {
            rules.SetAccessRuleProtection(true, false); rules.SetOwner(new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null));
            foreach (var who in new[] { WellKnownSidType.BuiltinAdministratorsSid, WellKnownSidType.LocalSystemSid }) rules.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(who, null), FileSystemRights.FullControl, pass, PropagationFlags.None, AccessControlType.Allow));
        }

        // ---- this program stays on the PC as long as Stipple does

        /// <summary>This program itself, read when it starts: later the file can have moved.</summary>
        public static byte[] Me;

        public static void Stay()
        {
            Directory.CreateDirectory(Home); if (!File.Exists(Program) || !File.ReadAllBytes(Program).SequenceEqual(Me)) File.WriteAllBytes(Program, Me);
            var shell = Type.GetTypeFromProgID("WScript.Shell"); var maker = Activator.CreateInstance(shell); var link = shell.InvokeMember("CreateShortcut", System.Reflection.BindingFlags.InvokeMethod, null, maker, new object[] { Shortcut });
            foreach (var pair in new[] { new[] { "TargetPath", Program }, new[] { "WorkingDirectory", Home }, new[] { "Description", "Switch between Windows and Stipple" } }) link.GetType().InvokeMember(pair[0], System.Reflection.BindingFlags.SetProperty, null, link, new object[] { pair[1] });
            link.GetType().InvokeMember("Save", System.Reflection.BindingFlags.InvokeMethod, null, link, null);
            using (var all = Machine) using (var key = all.CreateSubKey(Gone)) foreach (var pair in new[] { new[] { "DisplayName", "Stipple OS" }, new[] { "DisplayIcon", Program }, new[] { "UninstallString", "\"" + Program + "\" remove" }, new[] { "Publisher", "Stipple OS" }, new[] { "InstallLocation", Home } }) key.SetValue(pair[0], pair[1]);
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool MoveFileExW(string from, string to, uint how);
        public static void Leave()
        {
            using (var all = Machine) all.DeleteSubKeyTree(Gone, false);
            try { File.Delete(Shortcut); } catch (IOException) { }
            try
            {
                // a running program can't delete itself, but it can move away. The next restart deletes it there. (Not here: maybe Stipple is installed again before that.)
                var away = Path.Combine(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "Temp"), "Stipple-" + Guid.NewGuid().ToString("N") + ".exe");
                if (File.Exists(Program)) { File.Move(Program, away); MoveFileExW(away, null, 4); }
                File.Delete(LogFile); Directory.Delete(Home);
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { }                                    // a few small files stay, nothing depends on them
        }

        // ---- who sits in front of it

        [DllImport("secur32.dll", CharSet = CharSet.Unicode)] static extern bool GetUserNameExW(int format, StringBuilder name, ref uint size);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool GetKeyboardLayoutNameW(StringBuilder name);
        public static string Person { get { var name = new StringBuilder(256); uint size = 256; return GetUserNameExW(3, name, ref size) && name.Length > 0 ? name.ToString() : Environment.UserName; } }
        public static string Keyboard { get { var name = new StringBuilder(16); return GetKeyboardLayoutNameW(name) ? name.ToString() : ""; } }

        [DllImport("kernel32.dll")] static extern uint SetThreadExecutionState(uint state);
        /// <summary>The PC doesn't fall asleep while this is on.</summary>
        public static void Awake(bool on) { SetThreadExecutionState(on ? 0x80000001 : 0x80000000); }
    }
}
