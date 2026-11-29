#!/bin/bash
# Instalación en una máquina Ubuntu de Oracle Cloud (región Madrid).
# Se ejecuta una sola vez, como root, al arrancar la máquina por primera vez. En Oracle se pega como
# «script de inicialización» este texto de 3 líneas (con el token de GitHub):
#   #!/bin/bash
#   export TOKEN="github_pat_..."
#   curl -fsSL https://raw.githubusercontent.com/ammdg/APPs/main/partidos/servidor/instalar.sh | bash
#
# Qué hace:
#  - pone la hora de Madrid;
#  - crea el usuario «partidos» y guarda el token en /etc/partidos/token (solo lo lee ese usuario);
#  - cada 2 horas (de 7:17 a 23:17) descarga la última versión de actualizar.py y config.json del
#    repositorio y la ejecuta: lee la web oficial y, si hay cambios, sube partidos/datos.json.
#  - registro en /var/log/partidos.log
set -eu

TOKEN="${TOKEN:-}"
if [ -z "$TOKEN" ]; then echo "Falta el token de GitHub (variable TOKEN)" >&2; exit 1; fi
REPO_RAW="https://raw.githubusercontent.com/ammdg/APPs/main/partidos/servidor"

timedatectl set-timezone Europe/Madrid || ln -sf /usr/share/zoneinfo/Europe/Madrid /etc/localtime
id partidos >/dev/null 2>&1 || useradd --system --create-home --shell /usr/sbin/nologin partidos
mkdir -p /opt/partidos /etc/partidos
printf '%s' "$TOKEN" > /etc/partidos/token
chown partidos:partidos /etc/partidos/token /opt/partidos
chmod 600 /etc/partidos/token
touch /var/log/partidos.log && chown partidos:partidos /var/log/partidos.log

cat > /opt/partidos/ejecutar.sh <<EOF
#!/bin/bash
# Descarga la última versión del script (si falla, usa la que ya hay) y lo ejecuta.
cd /opt/partidos
for f in actualizar.py config.json; do
  curl -fsS --max-time 60 -o "\$f.nuevo" "$REPO_RAW/\$f" && mv "\$f.nuevo" "\$f" || rm -f "\$f.nuevo"
done
python3 actualizar.py --config config.json --token-file /etc/partidos/token
# El registro no crece sin límite: se quedan las últimas 2000 líneas.
tail -n 2000 /var/log/partidos.log > /opt/partidos/log.tmp && cat /opt/partidos/log.tmp > /var/log/partidos.log && rm -f /opt/partidos/log.tmp
EOF
chmod 755 /opt/partidos/ejecutar.sh
chown partidos:partidos /opt/partidos/ejecutar.sh

cat > /etc/cron.d/partidos <<'EOF'
17 7-23/2 * * * partidos /opt/partidos/ejecutar.sh >> /var/log/partidos.log 2>&1
EOF
chmod 644 /etc/cron.d/partidos
systemctl restart cron 2>/dev/null || systemctl restart crond 2>/dev/null || true

# Primera ejecución ahora mismo.
su -s /bin/bash partidos -c '/opt/partidos/ejecutar.sh >> /var/log/partidos.log 2>&1' || true
