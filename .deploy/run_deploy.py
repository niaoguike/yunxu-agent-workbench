import sys, time
import paramiko

HOST = "182.92.183.45"
USER = "root"
PASSWORD = "Gzh200612!"
PORT = 22
LOCAL = r"D:\Develop\yunxu-agent-workbench\.deploy"
SERVER_NAME = HOST
ORIGIN = f"http://{HOST}"


def run(client, command, timeout=600, echo=True):
    channel = client.get_transport().open_session()
    channel.settimeout(timeout)
    channel.exec_command(command)
    output = []
    while True:
        if channel.recv_ready():
            chunk = channel.recv(65536).decode("utf-8", "replace")
            output.append(chunk)
            if echo:
                print(chunk, end="", flush=True)
        if channel.recv_stderr_ready():
            chunk = channel.recv_stderr(65536).decode("utf-8", "replace")
            output.append(chunk)
            if echo:
                print(chunk, end="", flush=True)
        if channel.exit_status_ready() and not channel.recv_ready() and not channel.recv_stderr_ready():
            break
        time.sleep(0.2)
    code = channel.recv_exit_status()
    return code, "".join(output)


client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
print(f"connecting {USER}@{HOST}:{PORT} ...")
client.connect(HOST, port=PORT, username=USER, password=PASSWORD, timeout=20, banner_timeout=20, auth_timeout=20)

try:
    code, info = run(client, "cat /etc/os-release | head -3; uname -m; free -m | head -2; df -h / | tail -1; command -v docker || true; command -v nginx || true", timeout=60)
    print(info)
    if code != 0:
        sys.exit(code)

    sftp = client.open_sftp()
    sftp.put(r"C:\Users\51949\AppData\Local\Temp\yunxu-src.tar.gz", "/tmp/yunxu-src.tar.gz")
    with open(rf"{LOCAL}\nginx-yunxu.conf", encoding="utf-8") as fh:
        nginx = fh.read().replace("__SERVER_NAME__", SERVER_NAME)
    with sftp.open("/tmp/nginx-yunxu.conf", "w") as fh:
        fh.write(nginx)
    sftp.put(rf"{LOCAL}\setup.sh", "/tmp/setup.sh")
    sftp.close()

    code, _ = run(client, f"bash /tmp/setup.sh '{ORIGIN}' '{SERVER_NAME}'", timeout=1800)
    if code != 0:
        print(f"deploy failed with {code}")
        sys.exit(code)
    code, _ = run(client, "docker ps --format '{{.Names}} {{.Status}} {{.Ports}}'; systemctl is-active nginx; curl -fsS -o /dev/null -w 'local:%{http_code}\\n' http://127.0.0.1/")
    sys.exit(code)
finally:
    client.close()
