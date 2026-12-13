// Test-only observer: only dialogs owned by the explicitly supplied test PID.
using System;using System.Text;using System.IO;using System.Collections.Generic;using System.Runtime.InteropServices;using System.Threading;using System.Web.Script.Serialization;
class DialogWatch {
 delegate bool Callback(IntPtr h,IntPtr p);
 [DllImport("user32.dll")]static extern bool EnumWindows(Callback c,IntPtr p);
 [DllImport("user32.dll")]static extern bool EnumChildWindows(IntPtr h,Callback c,IntPtr p);
 [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern int GetWindowText(IntPtr h,StringBuilder b,int n);
 [DllImport("user32.dll")]static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
 static int Main(string[] args){
  uint owner=UInt32.Parse(args[0]);string report=args[1]; bool found=false;
  for(int i=0;i<1200&&!found;i++){
   EnumWindows(delegate(IntPtr h,IntPtr unused){
    uint pid;GetWindowThreadProcessId(h,out pid);if(pid!=owner)return true;
    var b=new StringBuilder(512);GetWindowText(h,b,512);string title=b.ToString();
    if(title!="已完成"&&title!="未完成"&&title!="请选择文件")return true;
    var contents=new List<string>();
    EnumChildWindows(h,delegate(IntPtr c,IntPtr p){var t=new StringBuilder(8192);GetWindowText(c,t,8192);if(t.Length>0)contents.Add(t.ToString());return true;},IntPtr.Zero);
    var result=new Dictionary<string,object>();result["title"]=title;result["owner_pid"]=pid;result["messages"]=contents;result["only_requested_PID_inspected"]=true;
    using(var writer=new StreamWriter(new FileStream(report,FileMode.CreateNew,FileAccess.Write),new UTF8Encoding(false)))writer.Write(new JavaScriptSerializer().Serialize(result));
    PostMessage(h,0x111,new IntPtr(1),IntPtr.Zero);found=true;return false;
   },IntPtr.Zero);if(!found)Thread.Sleep(100);
  }return found?0:1;
 }
}
