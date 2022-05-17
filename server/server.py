# coding=utf-8
import argparse
import json
import math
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
from paste import httpserver
# ------------------------------------------------------------------------------------------------------

class Blackboard():

    def __init__(self):
        self.content = dict()
        self.lock = Lock() # use lock when you modify the content

    def get_inverted_content(self):
        with self.lock:
            cnt = self.content
            cnt = dict(list(cnt.items())[::-1])
        return cnt

    def get_content(self):
        with self.lock:
            cnt = self.content
        return dict(cnt)

    def set_content(self, new_content):
        with self.lock:
            self.content = new_content
        return

    def set_element(self, element_id, new_element):
        with self.lock:
            if element_id in self.content.keys():
                self.content[element_id] = new_element
        return

    def add_element(self, new_element, uID):
        with self.lock:
            self.content[uID] = new_element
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
        self.curr_leader = -1
        self.logical_clock = 0
        self.queue = list(dict())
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
        self.post('/election', callback=self.post_election)
        # Start first election in parallel with delay if the server id is a potent of 2
        if math.log2(self.id).is_integer():
            self.do_parallel_task_after_delay(1, self.start_election)
    
    def parse_is_leader(self):
        if self.is_leader:
            return "Leader"
        else:
            return "Worker"

    def register_and_propagate(self, massage, i=1):
        if massage['0'] == 'election':
            print("Server {} has inserted his value {}".format(self.id, self.random_num))
            massage[str(self.id)] = str(self.random_num)
        next_svr_index = (self.servers_list.index(self.ip) + i) % 9
        try: 
            next_svr_ip = self.servers_list[next_svr_index]
        except:
            next_svr_ip = self.servers_list[0]
        print("Contacting Server: {}".format(next_svr_ip))
        success = self.contact_another_server(next_svr_ip, '/election', 'POST', massage)
        if not(success):
            print("Server {} was not reachable".format(next_svr_ip))
            self.register_and_propagate(massage, i+1)

    def start_election(self):
        print("Started election on Server: {}".format(self.id))
        election_massage = dict()
        election_massage['0'] = 'election'
        self.register_and_propagate(election_massage)

    # post on ('/election')
    def post_election(self):
        try:
            massage = dict(request.forms)
            print("Received election massage: {}".format(massage))
        except Exception as e:
            print("[ERROR] "+str(e))
        if massage['0'] == 'election':
            registered_ids = list(massage.keys())
            # If the id of the current server is not in the election massage
            # register and propagate it
            if not(str(self.id) in registered_ids):
                self.register_and_propagate(massage)
            else:
                curr_highest_id = -1
                curr_highest_score = -1
                for id in registered_ids:
                    if id == '0': continue
                    curr_score = int(massage[id])
                    if curr_score >= curr_highest_score:
                        curr_highest_id = int(id)
                        curr_highest_score = curr_score
                print("Highscorer is {} with {}".format(curr_highest_id, curr_highest_score))
                coordination_massage = dict()
                coordination_massage['0'] = 'coordination'
                coordination_massage[str(curr_highest_id)] = str(curr_highest_score)
                coordination_massage['-1'] = str(self.id)
                self.register_and_propagate(coordination_massage)
        else:
            keys = list(dict(massage).keys())
            coordinator = '-1'
            for key in keys:
                if key == '0': continue
                elif key == '-1':
                    election_starter = massage[key]
                else:
                    coordinator = key
            if coordinator == str(self.id):
                self.is_leader = True
            self.curr_leader = int(coordinator)
            if election_starter == str(self.id):
                print("ELECTION SUCCESSFULLY FINISHED. SERVER {} IS LEADER!".format(self.curr_leader))
                return
            print("Propagating, that Server {} will be the new leader".format(self.curr_leader))
            self.register_and_propagate(massage)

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
        method()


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
                if not success:
                    print("[WARNING ]Could not contact server {}".format(srv_ip))


    def propagate_to_leader(self, URI, req='POST', params_dict=None):
        leader_ip = '10.1.0.{}'.format(self.curr_leader)
        self.queue.append(params_dict)
        for que in self.queue:
            success = self.contact_another_server(leader_ip, URI, req, que)
            if not success:
                print("[WARNING ]Could not contact leader server {}".format(self.curr_leader))
                self.do_parallel_task_after_delay(0, self.start_election)
        if success:
            self.queue = list(dict())
                


    # post on ('/propagate')
    def post_propagate(self):
        try:
            dictt = request.forms
            print("Received: {}".format(dictt))
        except Exception as e:
            print("[ERROR] "+str(e))
        if self.is_leader:
            keys = list(dict(dictt).keys())
            operation_id = keys[0]
            elem = dictt[operation_id]
            if operation_id == 'del':
                self.blackboard.del_element(elem)
            elif operation_id == 'mod':
                elem_id = dictt[keys[1]]
                self.blackboard.set_element(elem_id, elem)
            else:
                elem_id = keys[0]
                self.blackboard.add_element(elem, elem_id)
            board = self.blackboard.get_content()
            self.propagate_to_all_servers('/propagate', 'POST', board)
        else:
            self.blackboard.set_content(dictt)
        


    # route to ('/')
    def index(self):
        if self.is_leader:
            print("I am the King!")
        # we must transform the blackboard as a dict for compatiobility reasons
        board = dict()
        content = self.blackboard.get_inverted_content()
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
        if self.is_leader:
            print("I am the King!")
        # we must transform the blackboard as a dict for compatibility reasons
        board = dict()
        content = self.blackboard.get_inverted_content()
        if not content:
            board[''] = ""
        else:
            board = content
        return template('server/templates/blackboard.tpl',
                        board_title=self.board_title,
                        board_dict=board.items())


    # post on ('/board')
    def post_board(self):
        try:
            # we read the POST form, and check for an element called 'entry'
            new_entry = request.forms.get('entry')
            print("Received: {}".format(new_entry))
        except Exception as e:
            print("[ERROR] "+str(e))
        elem_id = "{}.{}".format(self.id, self.logical_clock)
        self.logical_clock += 1
        if self.is_leader:
            self.blackboard.add_element(new_entry, elem_id)
            board = self.blackboard.get_content()
            self.propagate_to_all_servers('/propagate', 'POST', board)
            return template('server/templates/blackboard.tpl',
                        board_title=self.board_title,
                        board_dict=board.items())
        else:
            self.propagate_to_leader('/propagate', 'POST', {elem_id:new_entry})
        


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
            if self.is_leader:
                self.blackboard.del_element(element_id)
                board = self.blackboard.get_content()
                self.propagate_to_all_servers('/propagate', 'POST', board)
            else:
                self.propagate_to_leader('/propagate', 'POST', {'del':element_id})
        else:
            if self.is_leader:
                self.blackboard.set_element(element_id, new_entry)
                board = self.blackboard.get_content()
                self.propagate_to_all_servers('/propagate', 'POST', board)
            else:
                self.propagate_to_leader('/propagate', 'POST', {'mod':new_entry, 'id':element_id})

        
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
                   server='paste',
                   host=server_ip,
                   port=PORT)
    except Exception as e:
        print("[ERROR] "+str(e))


# ------------------------------------------------------------------------------------------------------
if __name__ == '__main__':
    main()
