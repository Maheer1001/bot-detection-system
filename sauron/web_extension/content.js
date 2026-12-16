const pageUrl = window.location.href;
const clientId = uuidv4();

function uuidv4() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'
    .replace(/[xy]/g, function (c) {
        const r = Math.random() * 16 | 0, 
            v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

const socket = new WebSocket("ws://localhost:26141");

socket.addEventListener("open", () => {
    console.log("Connected");
    socket.send("Hello server!");

    function send(message) {
        console.log(message);
        socket.send(`[${clientId}] [${pageUrl}] ${message}`);
    }
    
    document.body.addEventListener('click', (e) => {
        send('Clicked at (' + e.clientX + ', '+ e.clientY + ') on ' + e.target);
    });
    
    document.body.addEventListener('mousemove', (e) => {
      send('Mouse at (' + e.clientX + ', ' + e.clientY + ')');
    });
    
    document.body.addEventListener('mousedown', (e) => send('Button' + e.button + ' down'));
    document.body.addEventListener('mouseup', (e) => send('Button ' + e.button + ' up'));
    
    document.body.addEventListener('keydown', (e) => send('Key down'));
    document.body.addEventListener('keyup', (e) => send('Key up'));
});

socket.addEventListener("message", (event) => {
    console.log("Received:", event.data);
});

socket.addEventListener("close", () => {
    console.log("Disconnected");
});

socket.addEventListener("error", (error) => {
    console.error("WebSocket error:", error);
});
