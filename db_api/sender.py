import socket 

BUF_SIZE = 7 * 1024 * 1024 #20024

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

            # read exactly resp_len bytes
            resp_body = recvall(s, resp_len)

            # prepend len to text body
            data = resp_header + resp_body

            s.close()
        except socket.timeout:
            resp = 'client timeout'
    return resp_len,data

length,data = connect("127.0.0.1", 9000, "hello")
print(length,data.decode())