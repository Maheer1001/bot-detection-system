// Go to bottom of function
((session_id)=>{
    const author_id = "own_u" + session_id;
    const configuredUrl = "__SCANNER_WS_URL__";
    const url = configuredUrl.startsWith("__") ? "ws://localhost:26141" : configuredUrl;
    const configuredSource = "__SCANNER_SOURCE__";
    const source = configuredSource.startsWith("__") ? "own" : configuredSource;
    
    const BASE_DELAY = 1000;
    const MAX_DELAY = 30000;
    let attempts = 0;
    let shouldReconnect = true;
    let socket = null;
    let start_epoch_ms = null;
    
    function send({ event_type, ...data }) {
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ event_type, timestamp: new Date().toISOString(), data }));
        }
    }
    
    function connect() {
        socket = new WebSocket(url);
    
        socket.addEventListener("open", () => {
          attempts = 0;
    
            socket.send(JSON.stringify({ author_id, source, guard_session_id: session_id }));
            start_epoch_ms = performance.now();
        });
    
        socket.addEventListener("message", (event) => {
            if (JSON.parse(event.data).success === 0) {
                // Something went wrong, try reloading the page
                shouldReconnect = false;
                location.reload();
            }
        });
    
        socket.addEventListener("close", () => {
            if (!shouldReconnect) return;
    
            // Exponential backoff with jitter
            const exp = Math.min(MAX_DELAY, BASE_DELAY * 2 ** attempts);
            const delay = Math.random() * exp;
    
            attempts++;
            console.log(`Socket closed, reconnecting in ${Math.round(delay)}ms (attempt ${attempts})`);
            setTimeout(connect, delay);
        });
    
        socket.addEventListener("error", () => {
            socket.close();
        });
    
        return socket;
    }

    connect();
    
    // See project/backend/db/db.py ingest_event for wanted input field
    
    // ingest_event:
    //      // keystroke is a later me problem
    //      keystroke / segment (plus stuff with segments?)
    //          seq
    //          key
    //          t_down_ms
    //          t_up_ms
    //          is_repeat
    //          is_trusted
    //
    //      mouse
    //          event_idx       = 0,1,2,3,.... in arrival order
    //          t_ms            = ms since start_epoch_ms
    //          x_px
    //          y_px
    //          button          = [none | left | right]
    //          action          = [move | drag | press | release]
    //          window_category = "browsing"
    //          is_trusted      = event.isTrusted
    //          pointer_type    = [mouse | touch | pen] <- Don't think I can identify pen
    
    let mouse_idx = 0;
    let mouse_down = false;

    // Mouse Events        
    document.body.addEventListener('mousemove', (e) => {
        let action_name = "move";
        if (mouse_down) {
            action_name = "drag";
        }

        mouse_idx++;

        send({
            event_type: "mouse", 
            event_idx: mouse_idx - 1, 
            t_ms: Math.round(performance.now() - start_epoch_ms), 
            x_px: e.clientX, 
            y_px: e.clientY, 
            action: action_name, 
            window_category: "browsing", 
            is_trusted:  e.isTrusted, 
            pointer_type: "mouse"
        });
    });
    
    document.body.addEventListener('mousedown', (e) => {
        let button_name = null;
        if (e.button == 0) {
            button_name = "left";
        } else if (e.button == 2) {
            button_name = "right";
        }

        mouse_down = true;
        mouse_idx++;

        send({
            event_type: "mouse", 
            event_idx: mouse_idx - 1, 
            t_ms: Math.round(performance.now() - start_epoch_ms), 
            x_px: e.clientX, 
            y_px: e.clientY, 
            button: button_name, 
            action: "press", 
            window_category: "browsing", 
            is_trusted:  e.isTrusted, 
            pointer_type: "mouse"
        });
    });
    
    document.body.addEventListener('mouseup', (e) => {
        let button_name = null;
        if (e.button == 0) {
            button_name = "left";
        } else if (e.button == 2) {
            button_name = "right";
        }

        mouse_down = false;
        mouse_idx++;

        send({
            event_type: "mouse", 
            event_idx: mouse_idx - 1, 
            t_ms: Math.round(performance.now() - start_epoch_ms), 
            x_px: e.clientX, 
            y_px: e.clientY, 
            button: button_name, 
            action: "release", 
            window_category: "browsing", 
            is_trusted:  e.isTrusted, 
            pointer_type: "mouse"
        });
    });
    
    // // Touch Support
    // document.body.addEventListener('touchstart', (e) => {});
    // document.body.addEventListener('touchmove', (e) => {});
    // document.body.addEventListener('touchend', (e) => {});
    // document.body.addEventListener('touchcancel', (e) => {});
    
    // Keyboard Events
    let segment_no = 1;
    let key_seq = 0;
    const pending_keys = {};

    document.body.addEventListener('keydown', (e) => {
        if (e.target && e.target.type === 'password') return;
        if (start_epoch_ms === null) return;
        const t_down_ms = Math.round(performance.now() - start_epoch_ms);
        const key = e.key === ' ' ? 'Space' : String(e.key || '');
        const code = String(e.code || key || 'Unknown');
        if (!pending_keys[code]) pending_keys[code] = [];
        pending_keys[code].push({
            key,
            t_down_ms,
            is_repeat: Boolean(e.repeat),
            is_trusted: Boolean(e.isTrusted),
        });
    });

    document.body.addEventListener('keyup', (e) => {
        if (e.target && e.target.type === 'password') return;
        if (start_epoch_ms === null) return;
        const t_up_ms = Math.round(performance.now() - start_epoch_ms);
        const key = e.key === ' ' ? 'Space' : String(e.key || '');
        const code = String(e.code || key || 'Unknown');
        const queue = pending_keys[code];
        if (!queue || queue.length === 0) return;
        const rec = queue.shift();
        send({
            event_type: "keystroke",
            source,
            segment_no,
            seq: key_seq++,
            key: rec.key,
            t_down_ms: rec.t_down_ms,
            t_up_ms: Math.max(rec.t_down_ms, t_up_ms),
            is_repeat: rec.is_repeat,
            is_trusted: rec.is_trusted,
        });
    });

    window.addEventListener('biometric:segment-complete', () => {
        if (key_seq >= 12) {
            segment_no += 1;
            key_seq = 0;
        }
    });
    
    // All the way down here, this is where the session_id from the _HOST- cookie should be injected
})("__GUARD_SESSION_ID__");
