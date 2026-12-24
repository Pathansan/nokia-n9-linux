from gi.repository import Gio, GLib
b=Gio.bus_get_sync(Gio.BusType.SESSION,None)
N="org.freedesktop.secrets";P="/org/freedesktop/secrets"
def c(p,i,m,a): return b.call_sync(N,p,i,m,a,None,0,20000,None).unpack()
S="org.freedesktop.Secret.Service"
_,ses=c(P,S,"OpenSession",GLib.Variant("(sv)",("plain",GLib.Variant("s",""))))
col,=c(P,S,"ReadAlias",GLib.Variant("(s)",("default",)))
print("default",col)
print("locked",c(col,"org.freedesktop.DBus.Properties","Get",GLib.Variant("(ss)",("org.freedesktop.Secret.Collection","Locked"))) if col!="/" else "none")
print("unlock",c(P,S,"Unlock",GLib.Variant("(ao)",([col],))))
if col!="/":
    pr={"org.freedesktop.Secret.Item.Label":GLib.Variant("s","qa"),"org.freedesktop.Secret.Item.Attributes":GLib.Variant("a{ss}",{"qa":"1"})}
    it,prompt=c(col,"org.freedesktop.Secret.Collection","CreateItem",GLib.Variant("(a{sv}(oayays)b)",(pr,(ses,b"",b"pw",'text/plain'),True)))
    print(it,prompt); print(c(it,"org.freedesktop.Secret.Item","GetSecret",GLib.Variant("(o)",(ses,))))
    print(c(it,"org.freedesktop.Secret.Item","Delete",None))
