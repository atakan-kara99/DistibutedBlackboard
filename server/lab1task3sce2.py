import threading
import requests

def send_n_massages(n, serv_id):
    for i in range(n):
        res = requests.post('http://10.1.0.{}:80/board'.format(serv_id), data={'entry':'hello from server {}'.format(serv_id)})

def mod_massage_x(x, serv_id):
    res = requests.post('http://10.1.0.{}:80/board/{}'.format(serv_id, x), data={'id':'{}'.format(x), 'entry':'evil {} was here'.format(serv_id), 'delete':'0'})

for srv in range(1, 9):
    thread = threading.Thread(target=send_n_massages, args=(5,srv))
    thread.start()
    
for srv in range(1,9): 
    thread = threading.Thread(target=mod_massage_x, args=('3.0',srv))
    thread.start()