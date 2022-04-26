import requests

for srv in range(1,9):
    for i in range(5):
        res = requests.post('http://10.1.0.{}:80/board'.format(srv), data={'entry':'hello from server {}'.format(srv)})