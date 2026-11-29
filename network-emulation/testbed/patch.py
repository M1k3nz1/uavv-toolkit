import shutil
B = '/home/admin/netem'
s = open(B + '/sk/sidekick.py').read()
def sub1(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)
sub1('PATH="<deployment path>"', 'PATH="/home/admin/netem/dep"')
sub1("broker = 'MQTT BROKER'", "broker = '10.200.0.1'")
sub1('mqtt_client.Client(client_id)\n', 'mqtt_client.Client(client_id=client_id, callback_api_version=mqtt_client.CallbackAPIVersion.VERSION1)\n')
sub1('(duration<5)', '(duration<2)')
open(B + '/dep/sidekick.py', 'w').write(s)
shutil.copy(B + '/sk/json_parser.py', B + '/dep/json_parser.py')
print('patched ok')
