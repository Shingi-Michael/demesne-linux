import gi, sys
gi.require_version("Gtk","4.0")
from gi.repository import Gtk
def act(app):
    w=Gtk.ApplicationWindow(application=app,title="Mail · New message"); w.set_default_size(640,420)
    b=Gtk.Box(orientation=1,spacing=10,margin_top=20,margin_start=20,margin_end=20)
    to=Gtk.Entry(); to.set_placeholder_text("To"); b.append(to)
    body=Gtk.TextView(); body.set_size_request(-1,200); b.append(body)
    lab=Gtk.Label(label="not sent"); 
    s=Gtk.Button(label="Send"); s.connect("clicked",lambda *_: (lab.set_label("SENT to "+to.get_text()), print("SENT", to.get_text(), flush=True)))
    bold=Gtk.Button(label="Bold"); b.append(bold); b.append(s); b.append(lab)
    w.set_child(b); w.present()
a=Gtk.Application(application_id="org.demesne.TestMail"); a.connect("activate",act); a.run([])
