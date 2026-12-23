// Windows'un "Birlikte ac" listesini sorar / asks Windows for the "Open with" list.
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public static class BirlikteAc {
    [ComImport, Guid("F04061AC-1659-4A3F-A954-775AA57FC083"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAssocHandler {
        [PreserveSig] int GetName([MarshalAs(UnmanagedType.LPWStr)] out string ad);
        [PreserveSig] int GetUIName([MarshalAs(UnmanagedType.LPWStr)] out string ad);
    }
    [ComImport, Guid("973810AE-9599-4B88-9E4D-6EE98C9552DA"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IEnumAssocHandlers {
        [PreserveSig] int Next(int n, out IAssocHandler h, out int alinan);
    }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHAssocEnumHandlers(string uzanti, int filtre, out IEnumAssocHandlers e);

    public static string[] Liste(string uzanti) {
        var sonuc = new List<string>();
        IEnumAssocHandlers e; IAssocHandler h; int n; string yol, ad;
        SHAssocEnumHandlers(uzanti, 0, out e);
        while (e.Next(1, out h, out n) == 0 && n == 1) {
            h.GetName(out yol); h.GetUIName(out ad);
            sonuc.Add(ad + " | " + yol);
        }
        return sonuc.ToArray();
    }
}
