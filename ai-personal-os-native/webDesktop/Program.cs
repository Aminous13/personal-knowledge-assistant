using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace PersonalOS
{
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string report = args.Length == 2 && args[0] == "--verify-web" ? Path.GetFullPath(args[1]) : null;
            using (var workspace = new WorkspaceWindow(report))
            {
                Application.Run(workspace);
                return workspace.ExitCode;
            }
        }
    }

    internal sealed class WorkspaceWindow : Form
    {
        private const string Host = "workspace.personalos.local";
        private const string StartUrl = "https://" + Host + "/index.html";
        private const string KnowledgeError = "{\"status\":503,\"body\":\"{\\\"code\\\":\\\"MODEL_UNAVAILABLE\\\"}\"}";
        private const string ReadyScript =
            "(function(){var h=document.querySelector('h1'), qa=document.querySelector('.ka-ask textarea');" +
            "if(!h||!qa||!window.chrome.webview||!window.isSecureContext)return null;" +
            "localStorage.setItem('person-alos-probe','ok');" +
            "var saved=localStorage.getItem('person-alos-probe');localStorage.removeItem('person-alos-probe');" +
            "return {title:h.textContent,origin:location.origin,storage:saved,uuid:typeof crypto.randomUUID==='function'," +
            "wallpaper:!!document.documentElement.style.getPropertyValue('--ka-wallpaper-image')," +
            "legacyLink:!!document.querySelector('.ka-sidebar .ka-native-workspace')," +
            "ragMode:!!document.querySelector('.ka-model-mode input')};})()";

        private readonly string root = AppDomain.CurrentDomain.BaseDirectory;
        private readonly string reportPath;
        private readonly WebView2 web;
        private readonly CancellationTokenSource closing = new CancellationTokenSource();
        private readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 131072, RecursionLimit = 8 };
        private Process legacy;
        private bool answering;
        private ReminderTray reminders;
        private bool exiting;

        internal int ExitCode { get; private set; }

        internal WorkspaceWindow(string reportPath)
        {
            this.reportPath = reportPath;
            Text = "Personal OS";
            ClientSize = new Size(1280, 880);
            MinimumSize = new Size(420, 560);
            BackColor = Color.FromArgb(23, 35, 43);
            StartPosition = FormStartPosition.CenterScreen;
            if (reportPath != null)
            {
                Opacity = 0;
                ShowInTaskbar = false;
            }
            web = new WebView2 { Dock = DockStyle.Fill };
            Controls.Add(web);
            if (reportPath == null) reminders = new ReminderTray(() => { Show(); WindowState = FormWindowState.Normal; Activate(); if (web.CoreWebView2 != null) web.CoreWebView2.Navigate(StartUrl + "#/tasks"); }, () => { exiting = true; Close(); });
        }

        protected override async void OnShown(EventArgs args)
        {
            base.OnShown(args);
            try
            {
                string assets = Path.Combine(root, "web");
                if (!File.Exists(Path.Combine(assets, "index.html")))
                    throw new FileNotFoundException("网页资源缺失。请完整解压后再运行 Personal OS。");

                string profile = reportPath == null
                    ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                        "AI Personal OS", "KnowledgeWebView")
                    : Path.Combine(Path.GetTempPath(), "PersonalOS-Knowledge-verify-" + Guid.NewGuid().ToString("N"));
                var env = await CoreWebView2Environment.CreateAsync(null, profile);
                if (IsDisposed) return;
                await web.EnsureCoreWebView2Async(env);

                CoreWebView2 core = web.CoreWebView2;
                core.Settings.AreDevToolsEnabled = false;
                core.Settings.AreHostObjectsAllowed = false;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreBrowserAcceleratorKeysEnabled = false;
                core.SetVirtualHostNameToFolderMapping(Host, assets, CoreWebView2HostResourceAccessKind.Deny);
                core.NavigationStarting += (sender, e) => e.Cancel = !IsWorkspaceDocument(e.Uri);
                core.FrameNavigationStarting += (sender, e) => e.Cancel = true;
                core.NewWindowRequested += (sender, e) => e.Handled = true;
                core.PermissionRequested += (sender, e) => e.State = CoreWebView2PermissionState.Deny;
                core.WebMessageReceived += HandleMessage;
                await core.AddScriptToExecuteOnDocumentCreatedAsync("window.personalOsKnowledgeEnabled = true;");
                if (reportPath != null)
                    await core.AddScriptToExecuteOnDocumentCreatedAsync("localStorage.setItem('personal-os-knowledge-v1',JSON.stringify({sources:[{id:'verify',title:'每周复盘',body:'每周复盘从回顾目标开始，列出已完成事项，并安排下周行动。',kind:'MD',category:'验证',updated:1}],history:[],dismissed:[]}));");
                if (IsDisposed) return;
                core.Navigate(StartUrl);

                if (reportPath != null) await VerifyAsync(core);
            }
            catch (Exception problem)
            {
                if (IsDisposed) return;
                ExitCode = 1;
                if (reportPath == null)
                {
                    if (MessageBox.Show(this, "知识助手无法启动。请检查是否已完整解压并安装 Microsoft Edge WebView2 Runtime。"
                        + Environment.NewLine + Environment.NewLine + "现在打开原工作台？", Text,
                        MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes) OpenLegacy();
                }
                else File.WriteAllText(reportPath, problem.ToString());
                Close();
            }
        }

        private static bool IsWorkspaceDocument(string value)
        {
            Uri uri;
            return Uri.TryCreate(value, UriKind.Absolute, out uri) && uri.Scheme == Uri.UriSchemeHttps
                && uri.Host == Host && uri.IsDefaultPort && uri.AbsolutePath == "/index.html"
                && uri.Query.Length == 0 && uri.UserInfo.Length == 0;
        }

        private async void HandleMessage(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            if (!IsWorkspaceDocument(e.Source) || web.Source == null || !IsWorkspaceDocument(web.Source.ToString())) return;
            string message = e.WebMessageAsJson;
            if (message == "\"open-workspace\"")
            {
                OpenLegacy();
                return;
            }
            if (message.Length > json.MaxJsonLength || !message.StartsWith("{", StringComparison.Ordinal)) return;

            Dictionary<string, object> command;
            try { command = json.Deserialize<Dictionary<string, object>>(message); }
            catch (ArgumentException) { return; }
            catch (InvalidOperationException) { return; }
            object reminderType;
            if (command != null && command.TryGetValue("type", out reminderType) && (reminderType as string) != null && ((string)reminderType).StartsWith("reminders-", StringComparison.Ordinal)) {
                object snapshot;
                if ((string)reminderType == "reminders-sync" && command.TryGetValue("body", out snapshot) && snapshot is string && reminders != null) { try { reminders.Sync((string)snapshot); } catch (Exception) { } }
                ((CoreWebView2)sender).PostWebMessageAsJson(json.Serialize(new { type = "reminders-status", permission = reportPath == null ? "granted" : "denied" }));
                return;
            }
            object type, requestId, payload;
            Guid id;
            if (command == null || !command.TryGetValue("type", out type) || (type as string) != "knowledge-request"
                || !command.TryGetValue("id", out requestId) || !Guid.TryParseExact(requestId as string, "D", out id)
                || !command.TryGetValue("body", out payload) || !(payload is string)) return;

            string response = KnowledgeError;
            if (!answering)
            {
                answering = true;
                try
                {
                    var cancellation = closing.Token;
                    response = await Task.Run(() => RequestKnowledge((string)payload, cancellation), cancellation);
                }
                catch (Exception) { }
                finally { answering = false; }
            }
            if (!IsDisposed && web.Source != null && IsWorkspaceDocument(web.Source.ToString()))
            {
                var core = (CoreWebView2)sender;
                core.PostWebMessageAsJson(json.Serialize(new { type = "knowledge-request", id = requestId, reply = response }));
            }
        }

        private string RequestKnowledge(string body, CancellationToken cancellation)
        {
            string runtime = Path.Combine(root, "legacy", "app", "backend");
            var start = new ProcessStartInfo {
                FileName = Path.Combine(runtime, "python.exe"),
                Arguments = "-I -X utf8 -B -m app.knowledge_bridge" + (reportPath != null ? " --verify" : ""),
                WorkingDirectory = runtime,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardInput = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8
            };
            if (reportPath != null)
            {
                start.EnvironmentVariables.Remove("DASHSCOPE_API_KEY");
                start.EnvironmentVariables.Remove("PERSONAL_OS_BAILIAN_ENDPOINT");
                start.EnvironmentVariables["PERSONAL_OS_DB"] = reportPath + ".unused-db";
            }
            using (var worker = Process.Start(start))
            using (cancellation.Register(() => StopProcess(worker)))
            {
                worker.BeginErrorReadLine();
                var output = worker.StandardOutput.ReadToEndAsync();
                byte[] bytes = Encoding.UTF8.GetBytes(body);
                if (bytes.Length > 65536)
                {
                    StopProcess(worker);
                    return KnowledgeError;
                }
                var input = worker.StandardInput.BaseStream;
                var write = input.WriteAsync(bytes, 0, bytes.Length, cancellation);
                if (!write.Wait(5000))
                {
                    StopProcess(worker);
                    return KnowledgeError;
                }
                worker.StandardInput.Close();
                if (!worker.WaitForExit(118000))
                {
                    StopProcess(worker);
                    return KnowledgeError;
                }
                string reply = output.GetAwaiter().GetResult().Trim();
                return worker.ExitCode == 0 && reply.Length > 0 && reply.Length <= 90000 ? reply : KnowledgeError;
            }
        }

        private static void StopProcess(Process process)
        {
            try { if (!process.HasExited) process.Kill(); }
            catch (InvalidOperationException) { }
            catch (System.ComponentModel.Win32Exception) { }
        }

        protected override void OnFormClosing(FormClosingEventArgs args) {
            if (reportPath == null && !exiting && reminders != null && reminders.Enabled && args.CloseReason == CloseReason.UserClosing) { args.Cancel = true; Hide(); }
            base.OnFormClosing(args);
        }
        protected override void OnFormClosed(FormClosedEventArgs args)
        {
            if (reminders != null) reminders.Dispose();
            closing.Cancel();
            closing.Dispose();
            base.OnFormClosed(args);
        }

        private void OpenLegacy()
        {
            if (legacy != null && !legacy.HasExited) return;
            string executable = Path.Combine(root, "legacy", "PersonalOS.exe");
            try
            {
                if (legacy != null) legacy.Dispose();
                legacy = Process.Start(new ProcessStartInfo {
                    FileName = executable,
                    WorkingDirectory = Path.GetDirectoryName(executable),
                    UseShellExecute = true
                });
            }
            catch (Exception problem)
            {
                MessageBox.Show(this, "无法打开原工作台。" + Environment.NewLine + problem.Message, Text,
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private async Task VerifyAsync(CoreWebView2 core)
        {
            // Verification source is seeded before page scripts, in a separate temporary profile.
            for (int count = 0; count < 100; count++)
            {
                await Task.Delay(200);
                if (IsDisposed) return;
                string ready = await core.ExecuteScriptAsync(ReadyScript);
                if (ready == "null" || ready.IndexOf("\"wallpaper\":true", StringComparison.Ordinal) < 0) continue;
                if (await core.ExecuteScriptAsync("!!document.querySelector('.ka-library') && document.querySelector('.ka-library').textContent.includes('每周复盘')") != "true") continue;
                string mode = await core.ExecuteScriptAsync(
                    "(function(){var input=document.querySelector('.ka-model-mode input'), prompt=document.querySelector('.ka-prompts button');" +
                    "if(!input||!prompt||input.checked)return false;input.click();prompt.click();return true;})()");
                if (mode != "true") throw new InvalidOperationException("Knowledge answer mode did not start");
                bool fallback = await WaitForKnowledgeFallbackAsync(core);
                var report = json.Deserialize<Dictionary<string, object>>(ready);
                report["ragFallback"] = fallback;
                File.WriteAllText(reportPath, json.Serialize(report));
                ExitCode = ready.Contains("\"storage\":\"ok\"") && ready.Contains("\"uuid\":true")
                    && ready.Contains("\"legacyLink\":true") && fallback ? 0 : 1;
                Close();
                return;
            }
            throw new TimeoutException("Local knowledge workspace did not signal ready");
        }

        private static async Task<bool> WaitForKnowledgeFallbackAsync(CoreWebView2 core)
        {
            const string check = "(function(){var status=document.querySelector('.ka-model-status');" +
                "return !!status && status.textContent.includes('API Key') && !!document.querySelector('.ka-citation');})()";
            for (int count = 0; count < 100; count++)
            {
                if (await core.ExecuteScriptAsync(check) == "true") return true;
                await Task.Delay(100);
            }
            return false;
        }
    }
}


namespace PersonalOS
{
    internal sealed class ReminderTray : IDisposable
    {
        private readonly NotifyIcon tray;
        private readonly System.Windows.Forms.Timer timer;
        private readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 1048576 };
        private readonly string path = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "AI Personal OS", "reminders.json");
        private Dictionary<string, object> snapshot;
        private HashSet<string> delivered = new HashSet<string>();

        public bool Enabled
        {
            get
            {
                object value;
                return snapshot != null && snapshot.TryGetValue("enabled", out value)
                    && value is bool && (bool)value;
            }
        }

        internal ReminderTray(Action open, Action quit)
        {
            tray = new NotifyIcon { Icon = SystemIcons.Information, Text = "Personal OS", Visible = true };
            var menu = new ContextMenuStrip();
            menu.Items.Add("打开 Personal OS", null, (sender, args) => open());
            menu.Items.Add("退出", null, (sender, args) => quit());
            tray.ContextMenuStrip = menu;
            tray.DoubleClick += (sender, args) => open();
            tray.BalloonTipClicked += (sender, args) => open();
            try
            {
                if (File.Exists(path))
                {
                    var saved = json.Deserialize<Dictionary<string, object>>(File.ReadAllText(path));
                    snapshot = json.Deserialize<Dictionary<string, object>>((string)saved["snapshot"]);
                    foreach (var item in (System.Collections.IEnumerable)saved["delivered"])
                        delivered.Add((string)item);
                }
            }
            catch (Exception)
            {
                snapshot = null;
            }
            timer = new System.Windows.Forms.Timer { Interval = 15000 };
            timer.Tick += (sender, args) => Tick();
            timer.Start();
        }

        internal void Sync(string raw)
        {
            var next = json.Deserialize<Dictionary<string, object>>(raw);
            if (!(next["enabled"] is bool)) throw new ArgumentException();
            int count = 0;
            var ids = new HashSet<string>();
            foreach (Dictionary<string, object> task in (System.Collections.IEnumerable)next["tasks"])
            {
                var id = task["id"] as string;
                var title = task["title"] as string;
                double at = Convert.ToDouble(task["at"]);
                if (++count > 1000 || String.IsNullOrEmpty(id) || id.Length > 128 || !ids.Add(id)
                    || String.IsNullOrEmpty(title) || title.Length > 500 || at <= 0
                    || Double.IsInfinity(at) || Double.IsNaN(at))
                    throw new ArgumentException();
            }
            var active = new HashSet<string>();
            foreach (Dictionary<string, object> task in (System.Collections.IEnumerable)next["tasks"])
            {
                active.Add(task["id"] + ":" + Convert.ToDouble(task["at"])
                    .ToString(System.Globalization.CultureInfo.InvariantCulture));
            }
            delivered.IntersectWith(active);
            snapshot = next;
            Save();
            Tick();
        }

        private void Save()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var temporary = path + ".tmp";
            File.WriteAllText(temporary, json.Serialize(new {
                snapshot = json.Serialize(snapshot),
                delivered = new List<string>(delivered)
            }));
            if (File.Exists(path)) File.Replace(temporary, path, null);
            else File.Move(temporary, path);
        }

        private void Tick()
        {
            if (!Enabled) return;
            try
            {
                foreach (Dictionary<string, object> task in (System.Collections.IEnumerable)snapshot["tasks"])
                {
                    double at = Convert.ToDouble(task["at"]);
                    string key = task["id"] + ":" + at.ToString(System.Globalization.CultureInfo.InvariantCulture);
                    double now = (DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds;
                    if (at > now || delivered.Contains(key)) continue;
                    delivered.Add(key);
                    Save();
                    tray.ShowBalloonTip(10000, "待办提醒", (string)task["title"], ToolTipIcon.Info);
                }
            }
            catch (Exception) { }
        }

        public void Dispose()
        {
            timer.Stop();
            timer.Dispose();
            tray.Visible = false;
            tray.Dispose();
        }
    }
}
