const LOGIN_VIEW = 'login-section'
const REG_VIEW = 'register-section'
const MSG_VIEW = 'messages-section'
const FIL_VIEW = 'filter-section'
const MSG_CONTAINER = 'messages-container'
const FIL_MSG_CONTAINER = 'filter-messages-container'
const POLLING_INTERVAL = 7.5 * 1000;
let currRenderedHTML = "";



function onPageLoad() {
    // On page load, check login status via API
    clearAllFormFields();
    checkLoginStatus();
}

function clearAllFormFields() {
    document.getElementById("login-username").value = "";
    document.getElementById("login-password").value = "";
    document.getElementById("register-username").value = "";
    document.getElementById("register-password").value = "";
    document.getElementById("new-message-text").value = "";
    document.getElementById("filter-input").value = "";
}

function showSection(sectionId) {
    // Hide all sections
    document.getElementById(LOGIN_VIEW).style.display = "none";
    document.getElementById(REG_VIEW).style.display = "none";
    document.getElementById(MSG_VIEW).style.display = "none";

    // Show the requested section
    document.getElementById(sectionId).style.display = "block";
}

function parsePageLoadReq(xhr) {
    if (xhr.status === 200) {
        document.getElementById("current-user").innerText = xhr.responseText;
        displayAllMessages()
        showSection("messages-section");
    } else {
        showSection("register-section");
    }
}

function checkLoginStatus() {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "/api/session", false);
    xhr.withCredentials = true;
    xhr.send();
    xhr.onload = parsePageLoadReq(xhr);
}

function login() {
    var xhr = new XMLHttpRequest();
    var username = document.getElementById("login-username").value
    var password = document.getElementById("login-password").value
    if (username.length > 0 && password.length > 0) {
        const data = { username: username, password: password };
        console.log(username, password)
        console.log(data)
        xhr.open("POST", "/api/login", false);
        xhr.setRequestHeader("Content-Type", "application/json");
        xhr.send(JSON.stringify(data));


        if (xhr.status == 200) {
            showSection(MSG_VIEW)
            console.log(xhr.responseText)
            document.getElementById("current-user").innerText = username;
            console.log("LOGIN SUCCESS")
        }
        else if (xhr.status == 401) {
            alert(xhr.responseText)
            console.log("LOGIN FAILURE")
        }
    }
    else {
        if (password.length <= 0) {
            alert("Password field cannot be empty")
        }
        else if (username.length <= 0) {
            alert("Username field cannot be empty")
        }
    }
}

function register() {
    var xhr = new XMLHttpRequest();
    var username = document.getElementById("register-username").value
    var password = document.getElementById("register-password").value
    if (username.length > 0 && password.length > 0) {
        const data = { username: username, password: password };
        console.log(username, password)
        console.log(data)
        xhr.open("POST", "/api/user", false);
        xhr.setRequestHeader("Content-Type", "application/json");
        xhr.send(JSON.stringify(data));


        console.log(xhr.status);
        if (xhr.status == 200) {
            showSection(LOGIN_VIEW)
            console.log("REGISTER SUCCESS")
        }
        else if (xhr.status == 401) {
            alert(xhr.responseText)
            console.log("REGISTER FAILURE")
        }

    }
    else {
        if (password.length <= 0) {
            alert("Password field cannot be empty")
        }
        else if (username.length <= 0) {
            alert("Username field cannot be empty")
        }
    }
}

function deleteMessage(id) {
    var xhr = new XMLHttpRequest();
    xhr.open('DELETE', '/api/messages/' + id, false);
    xhr.withCredentials = true;
    xhr.send()

    if (xhr.status == 200) {
        removeMessage(id)
    }
    else {
        // 401 status code????
        alert("Unauthorized behaviour")
    }
}

function sendMessage() {
    var xhr = new XMLHttpRequest();
    xhr.open("POST", '/api/messages', false);
    xhr.withCredentials = true;
    xhr.setRequestHeader("Content-Type", "text/plain");

    var input = document.getElementById("new-message-text").value.trim();
    console.log(input);
    xhr.send(input)
    document.getElementById("new-message-text").value = "";


    if (xhr.status != 200) {
        alert("Session Timed Out, Refresh and Login")
    }
}

function filterMessageByTime() {
    var xhr = new XMLHttpRequest();
    let input = document.getElementById("filter-input").value.trim();
    timeFilter = parseInt(input);
    if (isNaN(timeFilter)) {
        alert("Please Enter an Integer only")
    }
    else {
        xhr.open('GET', '/api/messages?last=' + timeFilter, false);
        xhr.withCredentials = true;
        xhr.send()

        console.log("FILTER MESSAGE STATUS: " + xhr.status)
        if (xhr.status == 200) {
            document.getElementById(MSG_CONTAINER).style.display = "none";
            document.getElementById(FIL_MSG_CONTAINER).style.display = "block";
            clearContainer(FIL_MSG_CONTAINER)
            displayMessages(xhr.responseText, FIL_MSG_CONTAINER);
        }
        else {
            alert("Bad Request")
        }
    }
}

function removeMessage(id) {
    clearContainer("div-" + id)
}

function displayMessages(responseText, divID) {
    readID = 0
    if (responseText.length > 0) {
        lines = responseText.trim().split("\n")
        for (i = 0; i < lines.length; i++) {
            let obj = JSON.parse(lines[i].trim())
            readID = obj.id
            addMessage(obj.id, obj.author, obj.text, obj.timestamp, divID)
        }
    }
    return readID;
}

function resetMessages() {
    document.getElementById(MSG_CONTAINER).style.display = "block";
    document.getElementById(FIL_MSG_CONTAINER).style.display = "none";
    clearContainer(MSG_CONTAINER)
    displayAllMessages()
}

const intervalID = setInterval(displayAllMessages, POLLING_INTERVAL);
function displayAllMessages() {
    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/api/messages/all', false);
    xhr.withCredentials = true;
    xhr.send()

    clearContainer(MSG_CONTAINER)
    displayMessages(xhr.responseText, MSG_CONTAINER)
}

function formatTimestamp(ts) {
    var date = new Date(ts);
    return date.toLocaleString();  // e.g., "2025-11-04 3:15 PM"
}

function formatMessage(id, username, text, timestamp) {
    // <em>(2025-11-04 3:15 PM)</em><br>
    // Hello everyone!<br><br></br>
    let x = `<strong> ${username} </strong><em> ( ${timestamp} ) </em><input type=\"button\" value=\"delete\" onclick = \"deleteMessage(${id})\"style=\"float: right;\"><br> ${id} : ${text} <br><hr>`;
    return x
}

function addMessage(id, username, text, timestamp, viewId) {
    var messagesView = document.getElementById(viewId)

    var messageDiv = document.createElement("div")
    messageDiv.id = "div-" + id;
    messageDiv.innerHTML = formatMessage(id, username, text, timestamp)

    messagesView.appendChild(messageDiv)
    // messagesView.append(messageDiv)
    // messagesView.scrollTop = messagesView.scrollHeight;
}

function clearContainer(divID) {
    let container = document.getElementById(divID);
    container.innerHTML = ""; // clears all existing divs
}

function logout() {
    var xhr = new XMLHttpRequest();
    xhr.open('DELETE', "/api/login", false);
    xhr.withCredentials = true;
    xhr.send();

    if (xhr.status == 200) {
        console.log("successfully set the expiration date of cookie to past");
    }
    else if (xhr.status == 201) {
        console.log("ERROR OCCURRED");
        /*
         Error occurred, either:
            * cookie not present in request, so how did the user get to message then ?
            * the cookie sent in request header is not currently assigned to any user, so how did the client get that cookie?
        */
    }
    showSection(REG_VIEW)
}


/* FURTHER FUCNTIONS TO CONTROL RE-RENDERING */

function getInnerHTML(divID) {
    return document.getElementById(divID).innerHTML;
}

function arrangeNewHTML(responseText) {
    htmlText = ""
    if (responseText.length > 0) {
        lines = responseText.trim().split("\n")
        for (i = 0; i < lines.length; i++) {
            let obj = JSON.parse(lines[i].trim())
            htmlText += formatMessage(obj.id, obj.author, obj.text, obj.timestamp)
        }
    }
    return htmlText;
}

function replaceInnerHTML(htmlText, divID) {
    document.getElementById(divID) = htmlText;
}