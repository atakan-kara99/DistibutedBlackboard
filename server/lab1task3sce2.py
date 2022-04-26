import requests

for srv in range(1,9):
    for i in range(5):
        res = requests.post('http://10.1.0.{}:80/board'.format(srv), data={'entry':'hello from server {}'.format(srv)})

for srv in range(1,9): 
    res = requests.post('http://10.1.0.2:80/board/0', data={'id':'0', 'entry':'hello from server {}'.format(srv), 'delete':'0'})