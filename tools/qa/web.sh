cat > /usr/share/applications/qa-web.desktop <<X
[Desktop Entry]
Type=Application
Name=qa
NoDisplay=true
Exec=/usr/bin/cheip-web
X
python3 /root/qa/app.py qa-web org.gnome.Calendar; rm /usr/share/applications/qa-web.desktop
grep -v '^\[\| -> ' /tmp/app.log | head -5
