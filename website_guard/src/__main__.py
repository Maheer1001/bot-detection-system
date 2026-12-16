import asyncio
import json
import os

from dotenv import load_dotenv

from request import handler


async def main(config):
    host = config["address"]["host"]
    port = config["address"]["port"]

    print(f"Guard listening on {host}:{port}")
    if not os.getenv("GUARD_SESSION_SECRET"):
        print("GUARD_SESSION_SECRET is unset, so guard session ids are not signed")

    handle_client = lambda reader, writer: handler(reader, writer, config) 
    server = await asyncio.start_server(handle_client, host, port)

    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    load_dotenv()
    config_path = os.getenv("GUARD_CONFIG") or "config.json"
    with open(config_path, "r", encoding="utf-8") as file:
        config = json.loads(file.read())
    config["database"]["url"] = os.getenv("BACKEND_URL") or config["database"]["url"]
    config["captcha"]["url"] = os.getenv("CAPTCHA_URL") or config["captcha"]["url"]
    asyncio.run(main(config))
