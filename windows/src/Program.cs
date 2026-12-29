using System;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Stipple Setup")]
[assembly: AssemblyProduct("Stipple OS")]
[assembly: AssemblyDescription("Puts Stipple OS next to Windows")]

namespace Stipple
{
    static class Program
    {
        /// <summary>Where the installer comes from. windows/build.sh fills in the project's name on GitHub.</summary>
        static string Source { get { var project = Assembly.GetExecutingAssembly().GetCustomAttributes(typeof(AssemblyMetadataAttribute), false).Cast<AssemblyMetadataAttribute>().First(a => a.Key == "Project").Value; return "https://github.com/" + project + "/releases/"; } }

        [STAThread]
        static int Main(string[] words)
        {
#if LAB
            if (words.Length > 2 && words[0] == "practice") return Practice.Run(words[1], words[2], words.Length > 3 ? words[3] : null);
#endif
            Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false); Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
            Application.ThreadException += (s, e) => { new RealPc().Log("unexpected: " + e.Exception); MessageBox.Show("Something unexpected happened: " + e.Exception.Message, "Stipple Setup", MessageBoxButtons.OK, MessageBoxIcon.Warning); };
            using (var g = Graphics.FromHwnd(IntPtr.Zero)) { var area = Screen.PrimaryScreen.WorkingArea; Style.Scale = Math.Max(.6f, Math.Min(g.DpiX / 96, Math.Min(area.Width / 1020f, area.Height / 750f))); }                      // as large as this screen wants, but the window has to fit
#if LAB
            if (words.Length > 2) Style.Scale = float.Parse(words[2], System.Globalization.CultureInfo.InvariantCulture);
#endif
            Style.Load();
#if LAB
            if (words.Length > 1 && words[0] == "pictures") return Lab.Pictures(words[1]);
#endif
            bool alone; using (new Mutex(true, @"Global\StippleSetup", out alone))
            {
                if (!alone) { MessageBox.Show("Stipple Setup is open already.", "Stipple Setup"); return 1; }
                RealPc.Me = File.ReadAllBytes(Assembly.GetExecutingAssembly().Location);
                using (var window = new Window()) { var flow = new Flow(window, new RealPc(), Source, words.Contains("remove")); window.Shown += delegate { flow.Look(); }; Application.Run(window); }
            }
            return 0;
        }
    }
}
