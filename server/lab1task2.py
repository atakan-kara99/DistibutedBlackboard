
import requests
import threading

for i in range(5):
    res = requests.post('http://10.1.0.1:80/board', data={'entry':'hello from server 1'})


res = requests.post('http://10.1.0.2:80/board/1.0', data={'id':'1.0', 'entry':'hello from server 2', 'delete':'0'})


res = requests.post('http://10.1.0.3:80/board/1.1', data={'id':'1.1', 'entry':'hello from server 1', 'delete':'1'})