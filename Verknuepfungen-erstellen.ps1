# Legt die Verknüpfungen "Masterarbeit Tasks" auf dem Desktop und im Startmenü an.
# Die AppUserModelID sorgt dafür, dass das App-Fenster zur angehefteten Taskleisten-Verknüpfung gehört.
$ErrorActionPreference = "Stop"
$appDir = $PSScriptRoot
$aumid  = "MasterarbeitTasks.App"

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPropertyStore {
    void GetCount(out uint c);
    void GetAt(uint i, out PROPERTYKEY k);
    void GetValue(ref PROPERTYKEY k, out PROPVARIANT v);
    void SetValue(ref PROPERTYKEY k, ref PROPVARIANT v);
    void Commit();
}
[StructLayout(LayoutKind.Sequential, Pack = 4)]
struct PROPERTYKEY { public Guid fmtid; public uint pid; }
[StructLayout(LayoutKind.Explicit, Size = 24)]
struct PROPVARIANT { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p; }

[ComImport, Guid("0000010b-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPersistFile {
    void GetClassID(out Guid g);
    [PreserveSig] int IsDirty();
    void Load([MarshalAs(UnmanagedType.LPWStr)] string f, uint mode);
    void Save([MarshalAs(UnmanagedType.LPWStr)] string f, [MarshalAs(UnmanagedType.Bool)] bool remember);
    void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string f);
    void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string f);
}
[ComImport, Guid("00021401-0000-0000-C000-000000000046")]
class CShellLink {}

public static class LnkAumid {
    public static void Set(string path, string id) {
        var link = new CShellLink();
        var pf = (IPersistFile)link;
        pf.Load(path, 2);
        var ps = (IPropertyStore)link;
        var key = new PROPERTYKEY { fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid = 5 };
        var pv = new PROPVARIANT { vt = 31, p = Marshal.StringToCoTaskMemUni(id) };
        try { ps.SetValue(ref key, ref pv); ps.Commit(); pf.Save(path, true); }
        finally { Marshal.FreeCoTaskMem(pv.p); }
    }
}
"@

$targets = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop"))  "Masterarbeit Tasks.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "Masterarbeit Tasks.lnk")
)
$ws = New-Object -ComObject WScript.Shell
foreach ($path in $targets) {
    $lnk = $ws.CreateShortcut($path)
    $lnk.TargetPath       = Join-Path $appDir ".venv\Scripts\pythonw.exe"
    $lnk.Arguments        = '"' + (Join-Path $appDir "server.py") + '"'
    $lnk.WorkingDirectory = $appDir
    $lnk.IconLocation     = (Join-Path $appDir "static\app.ico") + ",0"
    $lnk.Description      = "Masterarbeit Tasks"
    $lnk.Save()
    [LnkAumid]::Set($path, $aumid)
    Write-Output "OK: $path"
}
