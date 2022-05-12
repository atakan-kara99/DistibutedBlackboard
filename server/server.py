# coding=utf-8
import argparse
import json
from os import nice
from random import randint, random
from sqlite3 import Timestamp
import sys
from threading import Lock, Thread
import time
import traceback
import bottle
from bottle import Bottle, request, template, run, static_file
import requests
# ------------------------------------------------------------------------------------------------------

class Blackboard():

    def __init__(self):
        self.content = dict()
        self.lock = Lock() # use lock when you modify the content

    def get_content(self):
        with self.lock:
            cnt = self.content
            sort_orders = sorted(cnt.items(), key=lambda x: int(x[1][1]))
            new_cnt = [ (x[0], x[1][0]) for x in sort_orders ]
        return dict(new_cnt)

    def set_content(self, new_content):
        with self.lock:
            self.content = new_content
        return

    def set_element(self, element_id, new_element):
        with self.lock:
            if element_id in self.content.keys():
                timestamp = self.content[element_id][1]
                self.content[element_id] = (new_element, timestamp)
        return

    def add_element(self, new_element, svr_id, timestamp):
        with self.lock:
            element_id = 0
            while element_id >= 0:
                uID = str(svr_id) + "." + str(element_id)
                if not (uID in self.content.keys()):
                    self.content[uID] = (new_element, timestamp)
                    break
                element_id += 1
        return

    def del_element(self, element_id):
        with self.lock:
            if element_id in self.content.keys():
                del self.content[element_id]
        return

# ------------------------------------------------------------------------------------------------------
class Server(Bottle):

    def __init__(self, ID, IP, servers_list, random_num):
        super(Server, self).__init__()
        self.blackboard = Blackboard()
        self.id = int(ID)
        self.ip = str(IP)
        self.servers_list = servers_list
        self.random_num = random_num
        self.is_leader = False
        # Set board title used by template()
        self.board_title = 'Server {} ({}) - {} ({})'.format(self.id,
                                                            self.ip,
                                                            self.parse_is_leader(),
                                                            self.random_num
                                                            )
        # list all REST URIs
        # if you add new URIs to the server, you need to add them here
        self.route('/', callback=self.index)
        self.get('/board', callback=self.get_board)
        self.post('/', callback=self.post_index)
        self.post('/board', callback=self.post_board)
        self.post('/propagate', callback=self.post_propagate)
        # we give access to the templates elements
        self.get('/templates/<filename:path>', callback=self.get_template)
        # You can have variables in the URI, here's an example
        self.post('/board/<element_id>', callback=self.post_board_elem) # where post_board takes an argument (String) called element_id
        
        # Start first election in parallel with delay
        self.do_parallel_task_after_delay(5, self.start_election, args=(1,1))
    
    def parse_is_leader(self):
        if self.is_leader:
            return "Leader"
        else:
            return "Worker"

    def start_election(self, a, b):
        election_massage = dict()
        election_massage[0] = 'election'
        election_massage[self.id] = self.random_num
        next_svr_index = self.servers_list.index(self.ip) + 1
        try: 
            next_svr_ip = self.servers_list[next_svr_index]
        except:
            next_svr_ip = self.servers_list[0]
        #self.contact_another_server(next_svr_ip, TODO, 'POST', election_massage)

    def do_parallel_task(self, method, args=None):
        # create a thread running a new task
        # Usage example: self.do_parallel_task(self.contact_another_server, args=("10.1.0.2", "/index", "POST", params_dict))
        # this would start a thread sending a post request to server 10.1.0.2 with URI /index and with params params_dict
        thread = Thread(target=method,
                        args=args)
        thread.daemon = True
        thread.start()


    def do_parallel_task_after_delay(self, delay, method, args=None):
        # create a thread, and run a task after a specified delay
        # Usage example: self.do_parallel_task_after_delay(10, self.start_election, args=(,))
        # this would start a thread starting an election after 10 seconds
        thread = Thread(target=self._wrapper_delay_and_execute,
                        args=(delay, method, args))
        thread.daemon = True
        thread.start()


    def _wrapper_delay_and_execute(self, delay, method, args):
        time.sleep(delay) # in sec
        method(*args)


    def contact_another_server(self, srv_ip, URI, req='POST', params_dict=None):
        # Try to contact another serverthrough a POST or GET
        # usage: server.contact_another_server("10.1.1.1", "/index", "POST", params_dict)
        success = False
        try:
            if 'POST' in req:
                res = requests.post('http://{}{}'.format(srv_ip, URI),
                                    data=params_dict)
            elif 'GET' in req:
                res = requests.get('http://{}{}'.format(srv_ip, URI))
            # result can be accessed res.json()
            if res.status_code == 200:
                success = True
        except Exception as e:
            print("[ERROR] "+str(e))
        return success


    def propagate_to_all_servers(self, URI, req='POST', params_dict=None):
        for srv_ip in self.servers_list:
            if srv_ip != self.ip: # don't propagate to yourself
                success = self.do_parallel_task(self.contact_another_server, args=(srv_ip, URI, req, params_dict))
                # if not success:
                    # print("[WARNING ]Could not contact server {}".format(srv_ip))


    # post on ('/propagate')
    def post_propagate(self):
        try:
            board = request.forms
            print("Received: {}".format(board))
        except Exception as e:
            print("[ERROR] "+str(e))
        keys = list(dict(board).keys())
        key = keys[0]
        elem = board[key]
        if 'new' == key:
            svr_id = board[keys[1]]
            timestamp = board[keys[2]]
            self.blackboard.add_element(elem, svr_id, timestamp)
        elif 'del' == key:
            self.blackboard.del_element(elem)
        else:
            element_id = board[keys[1]]
            self.blackboard.set_element(element_id, elem)
        


    # route to ('/')
    def index(self):
        # we must transform the blackboard as a dict for compatiobility reasons
        board = dict()
        content = self.blackboard.get_content()
        if not content:
            board[''] = ""
        else:
            board = content
        return template('server/templates/index.tpl',
                        board_title=self.board_title,
                        board_dict=board.items(),
                        members_name_string='Lorenz Tiedemann & Atakan Kara')


    # get on ('/board')
    def get_board(self):
        # we must transform the blackboard as a dict for compatibility reasons
        board = dict()
        content = self.blackboard.get_content()
        if not content:
            board[''] = ""
        else:
            board = content
        return template('server/templates/blackboard.tpl',
                        board_title=self.board_title,
                        board_dict=board.items())


    # post on ('/board')
    def post_board(self):
        timestamp = int(round(time.time()*1000))
        try:
            # we read the POST form, and check for an element called 'entry'
            new_entry = request.forms.get('entry')
            print("Received: {}".format(new_entry))
        except Exception as e:
            print("[ERROR] "+str(e))
        self.blackboard.add_element(new_entry, self.id, timestamp)
        board = self.blackboard.get_content()
        self.propagate_to_all_servers('/propagate', 'POST', {'new':new_entry, 'id':self.id, 'timestamp':timestamp})
        return template('server/templates/blackboard.tpl',
                        board_title=self.board_title,
                        board_dict=board.items())


    # post on ('/board/<element_id>')
    def post_board_elem(self, element_id):
        try:
            element_id = str(element_id)
            # we read the POST form, and check for an element called 'entry'
            new_entry = request.forms.get('entry')
            delete = request.forms['delete'] == '1'
            print("Received: {}:{}; Delete={}".format(element_id,new_entry,delete))
        except Exception as e:
            print("[ERROR] "+str(e))
        if delete:
            self.blackboard.del_element(element_id)
            self.propagate_to_all_servers('/propagate', 'POST', {'del':element_id})
        else:
            self.blackboard.set_element(element_id, new_entry)
            self.propagate_to_all_servers('/propagate', 'POST', {'mod':new_entry, 'id':str(element_id)})

        
    # post on ('/')
    def post_index(self):
        try:
            # we read the POST form, and check for an element called 'entry'
            new_entry = request.forms.get('entry')
            print("Received: {}".format(new_entry))
        except Exception as e:
            print("[ERROR] "+str(e))


    def get_template(self, filename):
        return static_file(filename, root='./server/templates/')
        

# ------------------------------------------------------------------------------------------------------
def main():
    PORT = 80
    parser = argparse.ArgumentParser(description='Your own implementation of the distributed blackboard')
    parser.add_argument('--id',
                        nargs='?',
                        dest='id',
                        default=1,
                        type=int,
                        help='This server ID')
    parser.add_argument('--servers',
                        nargs='?',
                        dest='srv_list',
                        default="10.1.0.1,10.1.0.2",
                        help='List of all servers present in the network')
    args = parser.parse_args()
    server_id = args.id
    server_ip = "10.1.0.{}".format(server_id)
    servers_list = args.srv_list.split(",")
    random_num = randint(0,20)

    try:
        server = Server(server_id,
                        server_ip,
                        servers_list,
                        random_num)
        bottle.run(server,
                   host=server_ip,
                   port=PORT)
    except Exception as e:
        print("[ERROR] "+str(e))


# ------------------------------------------------------------------------------------------------------
if __name__ == '__main__':
    main()
