
import requests
import threading


def send_n_massages(n, serv_id):
    for i in range(n):
        res = requests.post('http://10.1.0.{}:80/board'.format(serv_id), data={'entry':'hello from server {}'.format(serv_id)})


for i in range(1, 3):
    thread = threading.Thread(target=send_n_massages, args=(5,i))
    thread.start()