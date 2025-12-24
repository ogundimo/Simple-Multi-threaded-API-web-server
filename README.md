# Raw-Socket Database API + Web Server

A lightweight database service built with TCP raw sockets using a length-prefixed JSON protocol. Supports user management and messaging operations with built-in rate limiting.

## Architecture

```
.
├── README.md
├── .gitignore
├── requirements.txt
├── db_api/
│   ├── __init__.py
│   ├── DatabaseAPI.py       # TCP socket server with length-prefixed JSON
│   ├── sender.py            # Test client for database API
│   ├── MessageSDK.py        # Message operations (SQLite)
│   ├── UserSDK.py           # User operations (SQLite)
│   ├── message.py           # Message data model
│   └── user.py              # User data model
└── web_server/
    ├── __init__.py
    ├── server.py            # HTTP server connecting to database API
    └── static/
        ├── index.html
        └── app.js
```

## Protocol Specification

Communication uses TCP with length-prefixed JSON messages:

1. 4-byte big-endian integer containing payload length
2. UTF-8 encoded JSON payload of specified length

```
[4-byte length][JSON payload]
```

## API Reference

### GetUser

Retrieves user information by username.

Request:
```json
{
  "method": "GetUser",
  "user": "username"
}
```

Response:
```json
{
  "method": "GetUser",
  "status": 0,
  "user": {
    "user": "username",
    "pass": "password",
    "id": 1234
  }
}
```

### AddUser

Creates a new user account.

Request:
```json
{
  "method": "AddUser",
  "user": "username",
  "pass": "password"
}
```

Response:
```json
{
  "method": "AddUser",
  "status": 0,
  "user": {
    "user": "username",
    "pass": "password",
    "id": 1234
  }
}
```

### GetMessages

Fetches all recent messages. Timestamps are nanoseconds since Unix epoch.

Request:
```json
{
  "method": "GetMessages"
}
```

Response:
```json
{
  "method": "GetMessages",
  "status": 0,
  "msgs": [
    {
      "id": 9832,
      "time": 1761019462156727100,
      "author": "username",
      "msg": "Message content here"
    }
  ]
}
```

### NewMessage

Posts a new message. Server generates timestamp if not provided.

Request:
```json
{
  "method": "NewMessage",
  "author": "username",
  "msg": "Message content"
}
```

Response:
```json
{
  "method": "NewMessage",
  "status": 0,
  "id": 9832
}
```

### DeleteMessage

Removes a message by ID.

Request:
```json
{
  "method": "DeleteMessage",
  "id": 9832
}
```

Response:
```json
{
  "method": "DeleteMessage",
  "status": 0
}
```

## Rate Limiting

The server returns status code `271` when request rate exceeds limits. Clients must wait approximately 1 second before resuming operations. Multi-threaded clients should implement global backoff to reduce aggregate traffic.

## Setup and Execution

Install dependencies:
```bash
pip install -r requirements.txt
```

Start the database server:
```bash
python -m db_api.DatabaseAPI
```

Start the web server:
```bash
python -m web_server.server
```

Test the database API directly:
```bash
python -m db_api.sender
```

## Status Codes

- `0` - Operation successful
- `271` - Rate limit exceeded, implement backoff