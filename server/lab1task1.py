
import requests

for i in range(5):
    res = requests.post('http://10.1.0.1:80/board', data={'entry':'hello from server 1'})


for i in range(5):
    res = requests.post('http://10.1.0.2:80/board', data={'entry':'hello from server 2'})