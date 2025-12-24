from time import sleep
import pytz
import datetime
import os
import socket
import json
import threading
import uuid
import sys

import traceback

if len(sys.argv) != 2:
    print("Incorrect number of Arguments")
    sys.exit(0)

LINE_ENDING = "\r\n"
HOST = ''
PORT = 8080 #TODO: mkae this an argument the user passes in??
BUF_SIZE = 7 * 1024 * 1024 #20024

if(':' in sys.argv[1]):
    database_IP_and_port = sys.argv[1].split(':')
    try:
        database_IP = str(database_IP_and_port[0])
        database_Port = int(database_IP_and_port[1])
    except ValueError as e:
        print("Port numbers should be integers")
        print(e)
else:
    print("Incorrect Format:- `python3 server2.py hostname:port`")
    sys.exit(0)


logged_in_users = []

class UsernameCookie:
    username: str
    cookie:str

    def __init__(self,username:str, cookie:str):
        self.username = username
        self.cookie = cookie
    
    def get_username(self)->str:
        return self.username
    
    def get_cookie(self)->str:
        return self.cookie


class Message:
    id: int
    time: int
    author:str
    msg: str

    def __init__(self,id:int, time:int, author: str,msg:str,):
        self.id = id
        self.msg = msg
        self.author = author
        self.time = time

    def get_id(self) -> int:
        return self.id
    
    def get_time(self) -> int:
        return self.time
    
    def get_text(self) -> str:
        return self.msg
    
    def get_user(self) ->str:
        return self.author
        
    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.time,
            "author": self.author,
            "text": self.msg
        }


def create_response(status: int, headers: dict[str, str], 
            body: bytes) -> bytes:
    # r = "HTTP/1.1 {}".format(status)
    r = f"HTTP/1.1 {status}{LINE_ENDING}"
    for k, v in headers.items():
        r += f"{k}: {v}{LINE_ENDING}"
    r += LINE_ENDING
    r = r.encode()

    if body and len(body) > 0:
        r += body
    
    return r


def get_file_contents(path) -> bytes:
    if not os.path.exists(path):
        return None
    
    f = open(path, "rb")
    contents = f.read()
    f.close()
    return contents
    

def serve_static(sock, method, uri):
    body = get_file_contents("static" + uri)
    
    if body:
        resp = create_response(200, {"Content-Length": len(body)},body)
    else:
        resp = create_response(404, {}, None)

    sock.sendall(resp)


def extract_creds(user_info: str) -> tuple[str | None, str | None]:
    try:
        d = json.loads(user_info)
    except json.JSONDecodeError:
        return None, None
    return d.get("username"), d.get("password")


def find_user_with_cookie(cookie: str):
    user = None
    for u in logged_in_users:
        if(u.get_cookie() == cookie):
            user = u.get_username()
            break
    return user


def gmt_time_minus_one_minute():
    utc_now = datetime.datetime.now(pytz.utc)
    timezone = pytz.timezone('GMT')
    now = utc_now.astimezone(timezone)

    now_min = int(now.strftime('%M')) - 1
    format_min = "{:02}".format(now_min)

    formatted_now = now.strftime(f'%a, %d %b %Y %H:{format_min}:%S %Z')
    return formatted_now


def process_logout(headers, ):
    if("Cookie" not in headers):
        resp = create_response(201, {}, None)
    else:
        line = headers['Cookie']
        _,cookie = line.split("=", maxsplit=1)
        formatted_now = gmt_time_minus_one_minute()
        
        found = False
        index = -1
        for user in logged_in_users:
            index = index + 1
            if(user.get_cookie() == cookie):
                resp = create_response(200,{"Set-Cookie": "session_id="+ cookie +";Expires= " + formatted_now + ";" },None)
                # user.set_cookie("")
                del logged_in_users[index]
                found = True
                break
        
        if not found:
            resp = create_response(201,{},None)
    return resp


def process_delete_message(headers, msg_id):
    DELETE_MESSAGE = '{{\"method\": \"DeleteMessage\",\"id\": {message_id}}}'
    if("Cookie" not in headers):
        resp = create_response(401, {}, None)
    else:
        line = headers['Cookie']
        _,cookie = line.split("=", maxsplit=1)

        user_name = find_user_with_cookie(cookie)

        try:
            target_msg_id = int(msg_id)
        except (TypeError, ValueError):
            print('VALUE ERROR')
            resp = create_response(401, {}, None)

        cmd = DELETE_MESSAGE.format(message_id=msg_id)
        msgs = get_all_messages_from_DB()
        found_msg = False
        index = -1
        for message in msgs:
            index += 1
            if(message.get_id() == target_msg_id):
                if(user_name == message.get_user()):
                    found_msg = True
                    response = connect(database_IP,database_Port,cmd)
                    if response == b'':
                        error_message = "CONNECTION TIMEOUT"
                        resp = create_response(401, {"Content-Length": len(error_message)}, error_message.encode())
                    else:
                        try:
                            sevResp = json.loads(response[4:])
                            status = sevResp.get('status')
                            if(status  == 0):
                                resp = create_response(200, {}, None)
                            else:
                                error = sevResp.get('error')
                                print(error)
                                resp = create_response(401, {"Content-Length": len(error)}, error.encode())
                        except json.JSONDecodeError as e:
                            print('JSON ERROR')
                            resp = create_response(401, {}, None)
                        break
        if(not found_msg):
            resp = create_response(401, {}, None)
    return resp


def create_new_user(username,password): #✅ POST /api/user
    ADD_USER = '{{"method": "AddUser", "user": "{username}", "pass": "{password}"}}'
    cmd = ADD_USER.format(username=username, password=password)

    response = connect(database_IP, database_Port, cmd)
    if response == b'':
        error_message = "CONNECTION TIMEOUT"
        return create_response(401, {"Content-Length": len(error_message)}, error_message.encode())

    try:
        sevResp = json.loads(response[4:])
        status = sevResp.get('status')
        if status == 0:
            resp = create_response(200, {}, None)
        else:
            error = sevResp.get('error')
            resp = create_response(401, {"Content-Length": len(error)}, error.encode())
    except json.JSONDecodeError as e:
        error_message = "CONNECTION TIMEOUT"
        resp = create_response(401, {"Content-Length": len(error_message)}, error_message.encode())
    return resp


def create_new_session(username, password): # ✅POST /api/login
    GET_USER = '{{"method": "GetUser","user": "{username}"}}'
    cmd = GET_USER.format(username=username)
    cookie = str(uuid.uuid4())

    response = connect(database_IP, database_Port, cmd)
    if response == b'':
        error_message = "CONNECTION TIMEOUT"
        return create_response(401, {"Content-Length": len(error_message)}, error_message.encode())

    try:
        sevResp = json.loads(response[4:])
        print(response[4:])
        status = sevResp.get('status')

        if(status == 0):
            user = sevResp.get('user', [])
            user_name = user.get('user')
            user_password = user.get('pass')
            if(user_password == password):
                success = f"LOGIN SUCCESS\n{user_name}"
                logged_in_users.append(UsernameCookie(user_name, cookie))
                resp =  create_response(
                    200,
                    {"Content-Length": len(success), "Set-Cookie": "session_id = " + cookie + ";HttpOnly;"},
                    success.encode()
                )
        else:
            error = sevResp.get('error')
            resp = create_response(401, {"Content-Length": len(error)}, error.encode())
    except json.JSONDecodeError as e:
        error_message = "CONNECTION TIMEOUT"
        resp = create_response(401, {"Content-Length": len(error_message)}, error_message.encode())
    return resp


def create_new_message(headers, body): # ✅POST /api/messages
    resp =  create_response(401, {}, None)
    NEW_MESSAGE = '{{\"method\": \"NewMessage\",\"author\": \"{username}\",\"msg\": \"{message_text}\"}}'

    if 'Cookie' in headers:
        line = headers['Cookie']
        _, value = line.split("=", maxsplit=1)
        user = find_user_with_cookie(value)

        if user is not None:
            ascii_encoding = body.encode(encoding="ascii")
            utf_encoding = body.encode(encoding='utf-8')
            print(f'ASCII: \"{ascii_encoding}\"')
            print(f'UTF: \"{utf_encoding}\"')
            print(f'BODY: \"{body}\"')

            cmd = NEW_MESSAGE.format(username=user, message_text=body) 
            response = connect(database_IP,database_Port, cmd)

            if response != b'':
                try:
                    sevResp = json.loads(response[4:])
                    status = sevResp.get('status')
                    if status == 0:
                        resp =  create_response(200, {}, None)
                    else:
                        error = sevResp.get('error')
                        print("ERROR - /api/messages/ -> " + error)
                        resp = create_response(401, {"Content-Length": len(error)}, error.encode())
                except json.JSONDecodeError as e:
                    error_message = "CONNECTION TIMEOUT"
                    print("ERROR - /api/messages/ - JSONDecodeError")
                    resp = create_response(401, {"Content-Length": len(error_message)}, error_message.encode())
    
    return resp


def get_all_messages_from_DB() -> list:
    user_msgs = []
    GET_MESSAGES = '{\"method\": \"GetMessages\"}'
    response = connect(database_IP, database_Port, GET_MESSAGES)
    
    if response == b'':
        print("ERROR - EMPTY BYTES")
        return []
    
    
    try:
        # print(response[4:])
        obj = json.loads(response[4:])
        status = obj.get('status')
        if(status != 0):
            if status == 271:
                sleep(1.5)
            print(f"ERROR - {obj.get('error')}")
        else:
            print(int.from_bytes(response[0:4],'big'))
            print(len(response[4:]))
            messages = obj.get('msgs', [])
            for m in messages:
                user_msgs.append(Message(
                    m.get('id'),
                    m.get('time'),
                    m.get('author'),
                    m.get('msg')
                ))
    except json.JSONDecodeError as e:
        print()
        # print(response)
        # print(int.from_bytes(response[0:4],'big'))
        # print(len(response[4:]))
        print(e)
        print('ERROR - JSONDecodeError')
        return []
    return user_msgs


def get_all_messages(): # GET /api/messages/all
    msgs = get_all_messages_from_DB()
    if len(msgs) == 0:
        print("EMPTY LIST")
    response = ""
    for msg in msgs:
        response += f'{json.dumps(msg.to_dict())}\n'

    return create_response(
        200,
        {"Content-Length": len(response), "Content-Type": "application/json"},
        response.encode()
    )

def get_cookie_value(headers, name="session_id"):
    cookie_header = headers.get("Cookie")
    if not cookie_header:
        return None
    for part in cookie_header.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            if k.strip() == name:
                return v.strip()
    return None

def validate_session(headers):  # GET /api/login
    # Default: assume failure
    resp = create_response(201, {}, None)

    if "Cookie" not in headers:
        return resp  # No cookie, return 201

    line = headers['Cookie']
    try:
        value = get_cookie_value(headers, "session_id")
    except ValueError:
        return resp  # Malformed cookie, return 201

    for user in logged_in_users:
        if user.get_cookie() == value:
            body = user.get_username()
            resp = create_response(200, {"Content-Length": len(body)}, body.encode())
            break  # Found valid user, stop looping

    return resp


def get_messages_since(query): # GET /api/messages?last=<epoch>
    _, last = query.split('=', maxsplit=1)
    msgs = get_all_messages_from_DB()
    response = ""
    for m in msgs:
        if m.get_time() >= int(last):
            response += f'{json.dumps(m.to_dict())}\n'

    return create_response(
        200,
        {"Content-Length": len(response), "Content-Type": "application/json"},
        response.encode()
    )


def handle_request(sock):
    try:
        # Client sent a request
        data = sock.recv(10024).decode()
        req = data.split("\n")[0]
        print(req)
        method, uri, _ = req.split(" ")

        header_data, body = data.split("\r\n\r\n")
        header_lines = header_data.split("\n")[1:]
        headers = {}
        for line in header_lines:
            k, v = line.split(":", maxsplit=1)
            headers[k.strip()] = v.strip()
        

        print("Received request from", sock.getpeername(),":", method, uri)

        if method == "GET":
            try:
                if '?' in uri:
                    path, query = uri.split('?', maxsplit=1)
                else:
                    path, query = uri, None
                
                if path == '/':
                    serve_static(sock, method, '/index.html')
                    return 

                if path.startswith('/api/'):
                    resp = create_response(404, {}, None) # Default to 404 for unknown API endpoints

                    if path == '/api/messages':
                        if query is not None:
                            resp = get_messages_since(query)
                        else:
                            # Missing query string (e.g., ?last=)
                            resp = create_response(404, {}, None)

                    elif path == '/api/session':
                        resp = validate_session(headers)

                    elif path == '/api/messages/all':
                        resp = get_all_messages()

                    # Always send an API response (even errors)
                    sock.sendall(resp)
                    return

                # 3) Non-API path -> static assets (images, html, js, etc.)
                # Delegate FS checks + responses to serve_static
                serve_static(sock, method, path)
                pass
            except Exception:
                err = b'Internal Server Error'
                resp = create_response(500, {"Content-Length": len(err)}, err)
                sock.sendall(resp)
                        

        elif method == "POST":
            username,password = extract_creds(body)

            resp = create_response(404, {}, None)
            if(uri == "/api/user"): # creating a new user 
                resp = create_new_user(username, password)

            elif(uri == '/api/login'): # existing user logs in
                resp = create_new_session(username, password)
            
            elif(uri == '/api/messages'):
                resp = create_new_message(headers, body)
                
            sock.sendall(resp)


        elif method == "DELETE":
            cnt = uri.count('/')
            if(cnt == 2):
                if(uri == '/api/login'):
                    resp = process_logout(headers)       
            elif(cnt == 3):
                _,api,cmd,message_id = uri.split('/')
                resp = process_delete_message(headers,message_id) 
            else:
                resp = create_response(404,{},None)      
            
            sock.sendall(resp)
        else:

            resp = create_response(404, {}, None)
            sock.sendall(resp)
             

        sock.shutdown(socket.SHUT_RDWR)
    except Exception as e:
        print(traceback.format_exc())
        print("Error handling request from", sock.getpeername(),
              "\n", e,'\n')
    finally:
        sock.close()


def recvall(sock, n: int) -> bytes:
    chunks = []
    remaining = n
    while remaining > 0:
        chunk = sock.recv(min(BUF_SIZE, remaining))
        if chunk == b'':  # peer closed early
            # raise ConnectionError(f"Socket closed with {remaining} bytes left")
            print(f"Socket closed with {remaining} bytes left")
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def connect(host, port,message) -> bytes:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((host,port))
        try:
            num = len(message)
            val = num.to_bytes(4,'big')
            msg = val + message.encode()
            s.sendall(msg)

            # 4-byte length
            resp_header = recvall(s, 4)
            resp_len = int.from_bytes(resp_header, "big")

            # data = s.recv(BUF_SIZE)

            # read exactly resp_len bytes
            resp_body = recvall(s, resp_len)

            # prepend len to text body
            data = resp_header + resp_body

            s.close()
        except socket.timeout:
            resp = 'client timeout'
    return data

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST,PORT))
    s.listen()
    print("Listening on port 8080")

    while True:
        try:
            print('Waiting for a new Connection')
            conn, addr = s.accept()
            print(f'\nConnected by {addr}')
            thread = threading.Thread(target=handle_request, args=[conn])
            thread.start()
        except Exception as e:
            print("\nSomething happened!")
            os._exit(1)
            print(e)
        except KeyboardInterrupt as e:
            print("RIP")
            # clean up socket
            s.close()
            os._exit(1)
            sys.exit(0)
