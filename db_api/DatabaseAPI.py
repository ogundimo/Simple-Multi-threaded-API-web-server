import socket
import threading
import json
from typing import Any, Dict
import time
from db_api.MessageSDK import MessagesDB
from db_api.UserSDK import UsersDB
from db_api.user import User
from db_api.message import Message


# ------STATUS CODES-------
# 1 - MISSING FIELDS
# 2 - INVALID FORMAT
# 3 - ENTITY ALREADY EXISTS
# 4 - ENTITY NOT FOUND
# 271 - RATE LIMIT
# -------------------------

BUF_SIZE = 7 * 1024 * 1024  # keep consistent with your client
usersdb = UsersDB("users.db")
messagesdb = MessagesDB("messages.db")

# -------------------------
# Token Bucket Rate Limiter
# -------------------------
TB_LOCK = threading.Lock()

# (client_key, bucket) -> (tokens, last_refill_monotonic)
TB_STATE: dict[tuple[str, str], tuple[float, float]] = {}

# rate = tokens/sec, cap = max burst
TB_LIMITS = {
    "read":  {"rate": 7.0, "cap": 1.5},   # GetUser, GetMessages
    "write": {"rate": 1.5, "cap": 10.0},   # AddUser, NewMessage, DeleteMessage
    "other": {"rate": 0.5, "cap": 5.0},    # unknown/missing method
}

def tb_bucket_for_method(method: str) -> str:
    if method in ("GetUser", "GetMessages"):
        return "read"
    if method in ("AddUser", "NewMessage", "DeleteMessage"):
        return "write"
    return "other"

def tb_allow(client_key: str, bucket: str, cost: float = 1.0) -> bool:
    conf = TB_LIMITS[bucket]
    rate = conf["rate"]
    cap = conf["cap"]
    now = time.monotonic()

    with TB_LOCK:
        tokens, last = TB_STATE.get((client_key, bucket), (cap, now))

        # refill
        tokens = min(cap, tokens + (now - last) * rate)

        if tokens >= cost:
            TB_STATE[(client_key, bucket)] = (tokens - cost, now)
            return True

        TB_STATE[(client_key, bucket)] = (tokens, now)
        return False


def recvall(sock: socket.socket, n: int) -> bytes:
    """Receive exactly n bytes unless the peer closes early."""
    chunks = []
    remaining = n
    while remaining > 0:
        chunk = sock.recv(min(BUF_SIZE, remaining))
        if chunk == b"":
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def send_length_prefixed(sock: socket.socket, payload: bytes) -> None:
    """Send 4-byte big-endian length + payload."""
    sock.sendall(len(payload).to_bytes(4, "big") + payload)


def make_error_response(method: str, status: int, message: str) -> Dict[str, Any]:
    """
    Generic error response helper.
    You can adjust status codes / error structure to match your spec.
    """
    return {
        "method": method,
        "status": status,
        "error": message,
    }


# --------------------------
# TODO: Implement API methods
# --------------------------

def handle_get_user(req: Dict[str, Any]) -> Dict[str, Any]:
    """
    Request:
      {"method":"GetUser","user":"<username>"}

    Response:
      {"method":"GetUser","status":0,"user":{...}}
    """
    username = req.get("user")
    method = req.get("method")
    if not username:
        return make_error_response(method, 1, "MISSING FIELD: USER")

    # TODO: Look up user in your database by username
    # TODO: If not found, return an appropriate nonzero status and/or error message
    # TODO: If found, return the real user object

    if not isinstance(username, str) or not username:
        return make_error_response(method, 2, "INVALID FORMAT")

    u = usersdb.get_user_by_username(username)
    if u is None:
        return make_error_response(method, 4, "NOT FOUND") # not found

    return {"method": "GetUser", "status": 0, "user": u.to_api_dict()}


def handle_add_user(req: Dict[str, Any]) -> Dict[str, Any]:
    """
    Request:
      {"method":"AddUser","user":"<username>","pass":"<password>"}

    Response:
      {"method":"AddUser","status":0,"user":{...}}
    """
    username = req.get("user")
    password = req.get("pass")
    method = req.get("method")
    if not username:
        return make_error_response(method, 1, "MISSING FIELD: USER")
    if not password:
        return make_error_response(method, 1, "MISSING FIELD: PASS")
    
    if not isinstance(username, str) or not username:
        # return {"method": "AddUser", "status": 1}
        return make_error_response(method, 2, "INVALID FORMAT")
    if not isinstance(password, str) or not password:
        # return {"method": "AddUser", "status": 1}
        return make_error_response(method, 2, "INVALID FORMAT")


    # TODO: Insert new user into database
    # TODO: Handle duplicates (username already exists)
    # TODO: Return newly created user record (with generated id)

    created = usersdb.add_user(User(username, password))
    if created is None:
        return make_error_response(method, 3, "USERNAME ALREADY EXISTS") # e.g. username exists
        # return {"method": "AddUser", "status": 3}  

    return {"method": "AddUser", "status": 0, "user": created.to_api_dict()}


def handle_get_messages(req: Dict[str, Any]) -> Dict[str, Any]:
    """
    Request:
      {"method":"GetMessages"}

    Response:
      {"method":"GetMessages","status":0,"msgs":[...]}
    """
    # TODO: Query database for recent messages
    # TODO: Return list of messages with fields: id, time (ns), author, msg

    messages = messagesdb.get_messages(limit=50)
    return {
        "method": "GetMessages",
        "status": 0,
        "msgs": [m.to_api_dict() for m in messages],
    }


def handle_new_message(req: Dict[str, Any]) -> Dict[str, Any]:
    """
    Request:
      {"method":"NewMessage","author":"<username>","msg":"..."}

    Response:
      {"method":"NewMessage","status":0,"id":<new_id>}
    """
    author = req.get("author")
    msg = req.get("msg")
    method = req.get("method")
    if not author:
        return make_error_response(method, 1, "MISSING FIELD: AUTHOR")
    if msg is None:
        return make_error_response(method, 1, "MISSING FIELD: MSG")

    # TODO: Insert message into database
    # TODO: Use time in ns since epoch if your DB schema needs it (generate server-side)
    # TODO: Return the inserted message id

    if not isinstance(author, str) or not author:
        return make_error_response(method, 2, "INVALID FORMAT")
        # return {"method": "NewMessage", "status": 1}
    if not isinstance(msg, str):
        return make_error_response(method, 2, "INVALID FORMAT")
        # return {"method": "NewMessage", "status": 1}

    m = Message(author=author, msg=msg, time=time.time_ns())
    m = messagesdb.add_message(m)

    return {"method": "NewMessage", "status": 0, "id": m.id}


def handle_delete_message(req: Dict[str, Any]) -> Dict[str, Any]:
    """
    Request:
      {"method":"DeleteMessage","id":9832}

    Response:
      {"method":"DeleteMessage","status":0}
    """
    msg_id = req.get("id")
    method = req.get('method') 
    if msg_id is None:
        return make_error_response(method, 1, "MISSING FIELD: ID")

    # TODO: Delete message by id in database
    # TODO: If id doesn't exist, return nonzero status

    ok = messagesdb.delete_message(msg_id)
    if not ok:
        return make_error_response(method, 4, "NOT FOUND")  # not found / failed
        # return {"method": "DeleteMessage", "status": 1}  # not found / failed
    return {"method": "DeleteMessage", "status": 0}


def dispatch_request(req: Dict[str, Any]) -> Dict[str, Any]:
    """
    Routes request JSON to the correct handler based on req["method"].
    """
    method = req.get("method")
    if not method:
        return make_error_response("Unknown", 9, "MISSING FIELD: METHOD")

    if method == "GetUser":
        return handle_get_user(req)
    if method == "AddUser":
        return handle_add_user(req)
    if method == "GetMessages":
        return handle_get_messages(req)
    if method == "NewMessage":
        return handle_new_message(req)
    if method == "DeleteMessage":
        return handle_delete_message(req)

    return make_error_response(method, 7, f"UNKNOWN METHOD: \'{method}\'")


# --------------------------
# Socket server loop
# --------------------------

def handle_client(conn: socket.socket, addr) -> None:
    with conn:
        try:
            # 1) read 4-byte request length
            header = recvall(conn, 4)
            if len(header) < 4:
                print(f"[{addr}] disconnected before sending length header")
                return

            req_len = int.from_bytes(header, "big")
            if req_len <= 0 or req_len > 50 * 1024 * 1024:
                # sanity check; adjust max as needed
                resp = make_error_response("Unknown", 3, f"Invalid request length: {req_len}")
                send_length_prefixed(conn, json.dumps(resp).encode("utf-8"))
                return

            # 2) read request body (JSON)
            body = recvall(conn, req_len)
            if len(body) < req_len:
                print(f"[{addr}] closed early ({len(body)}/{req_len} bytes)")
                return

            # interpret as UTF-8 text (matches your client .encode())
            try:
                text = body.decode("utf-8")
            except UnicodeDecodeError:
                text = None

            print(f"[{addr}] received {req_len} bytes")
            if text is not None:
                print(f"[{addr}] text: {text!r}")
            else:
                print(f"[{addr}] raw bytes: {body[:64]!r}...")
            print()

            # 3) parse JSON
            try:
                req_obj = json.loads(body.decode("utf-8"))
                if not isinstance(req_obj, dict):
                    raise ValueError("Top-level JSON must be an object/dict")
            except Exception as e:
                resp = make_error_response("Unknown", 4, f"Invalid JSON: {e}")
                send_length_prefixed(conn, json.dumps(resp).encode("utf-8"))
                return
            
            # --- Rate limiting (token bucket) ---
            method = req_obj.get("method") or "Unknown"
            client_key = addr[0]  # per-IP
            bucket = tb_bucket_for_method(method)

            if not tb_allow(client_key, bucket):
                resp = make_error_response(method, 271, "RATE LIMITED")
                send_length_prefixed(conn, json.dumps(resp).encode("utf-8"))
                return

            # 4) dispatch
            resp_obj = dispatch_request(req_obj)

            # 5) send response JSON (length-prefixed)
            resp_bytes = json.dumps(resp_obj).encode("utf-8")
            send_length_prefixed(conn, resp_bytes)

        except Exception as e:
            print(f"[{addr}] server error: {e}")


def serve(host: str = "0.0.0.0", port: int = 9000) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, port))
        s.listen()
        print(f"API server listening on {host}:{port}")

        while True:
            conn, addr = s.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    serve(host="0.0.0.0", port=9000)
