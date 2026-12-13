// Test only. Loads the exact release form and drives its real button handler.
using System;using System.IO;using System.Reflection;using System.Collections.Generic;using System.Diagnostics;using System.Runtime.InteropServices;using System.Security.Cryptography;using System.Text;using System.Web.Script.Serialization;using System.Windows.Forms;
class GuiHarness {
 delegate bool Callback(IntPtr h,IntPtr p);
 [DllImport("user32.dll")]static extern bool EnumWindows(Callback c,IntPtr p);
 [DllImport("user32.dll")]static extern bool EnumChildWindows(IntPtr h,Callback c,IntPtr p);
 [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern int GetWindowText(IntPtr h,StringBuilder b,int n);
 [DllImport("user32.dll")]static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
 static string DialogText=null;
 static void Dismiss(){
  EnumWindows(delegate(IntPtr h,IntPtr unused){uint pid;GetWindowThreadProcessId(h,out pid);if(pid!=(uint)Process.GetCurrentProcess().Id)return true;
   var name=new StringBuilder(512);GetWindowText(h,name,512);string title=name.ToString();if(title!="已完成"&&title!="未完成"&&title!="请选择文件")return true;
   var text=new StringBuilder(title+"\n");EnumChildWindows(h,delegate(IntPtr c,IntPtr p){var b=new StringBuilder(8192);GetWindowText(c,b,8192);if(b.Length>0)text.AppendLine(b.ToString());return true;},IntPtr.Zero);
   DialogText=text.ToString();PostMessage(h,0x10,IntPtr.Zero,IntPtr.Zero);return false;
  },IntPtr.Zero);
 }
 static string Hash(string p){using(var f=File.OpenRead(p))using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(f)).Replace("-","").ToLowerInvariant();}
 static Control Find(Form f,string name){return f.Controls.Find(name,true)[0];}
 [STAThread] static int Main(string[] args){
  string exe=Path.GetFullPath(args[0]),source=Path.GetFullPath(args[1]),report=Path.GetFullPath(args[2]),mode=args[3];
  var data=new Dictionary<string,object>();
  try{
   Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
   var assembly=Assembly.LoadFile(exe);var form=(Form)Activator.CreateInstance(assembly.GetType("PatcherForm"),true);
   form.Show();Application.DoEvents();
   var timer=new System.Windows.Forms.Timer();timer.Interval=100;timer.Tick+=delegate{Dismiss();};timer.Start();
   Find(form,"sourcePath").Text=source;
   string output=Path.Combine(Path.GetDirectoryName(source),Path.GetFileNameWithoutExtension(source)+"_简体中文.iso");
   if(Find(form,"targetPath").Text!=output||!((TextBox)Find(form,"targetPath")).ReadOnly)throw new Exception("Automatic readonly output mismatch.");
   ((Button)Find(form,"startButton")).PerformClick();bool disabled=!Find(form,"startButton").Enabled&&!Find(form,"browseSource").Enabled;
   var watch=Stopwatch.StartNew();int beats=0;
   while(!Find(form,"startButton").Enabled||DialogText==null){Application.DoEvents();System.Threading.Thread.Sleep(15);beats++;if(watch.Elapsed.TotalSeconds>120)throw new Exception("GUI timeout");}
   timer.Stop();timer.Dispose();
   string status=Find(form,"statusText").Text;int percent=((ProgressBar)Find(form,"progressBar")).Value;
   string log=File.ReadAllText(output+".log.txt",Encoding.UTF8);
   if(mode=="success"&&(!File.Exists(output)||percent!=100||!DialogText.StartsWith("已完成")))throw new Exception("Success not verified");
   if(mode=="failure"&&(File.Exists(output)||percent==100||!DialogText.Contains("PARAM.SFO")))throw new Exception("Concrete mismatch error not verified");
   data["installer_sha256"]=Hash(exe);data["mode"]=mode;data["percent"]=percent;data["status"]=status;data["output_path"]=output;data["output_exists"]=File.Exists(output);data["partial_exists"]=File.Exists(output+".partial");
   data["log_exists"]=true;data["log"]=log;data["dialogs"]=DialogText;data["heartbeat_count"]=beats;data["controls_disabled_during_work"]=disabled;data["only_own_process_inspected"]=true;data["game_launched"]=false;
   form.Close();form.Dispose();File.WriteAllText(report,new JavaScriptSerializer().Serialize(data),new UTF8Encoding(false));return 0;
  }catch(Exception e){data["error"]=e.ToString();File.WriteAllText(report,new JavaScriptSerializer().Serialize(data),new UTF8Encoding(false));return 1;}
 }
}
