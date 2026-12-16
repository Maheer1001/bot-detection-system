import asyncio
from contextlib import asynccontextmanager

class ConnectionPool:
    instance = None

    def __new__(cls, *args, **kwargs):
        if cls.instance == None:
            cls.instance = super().__new__(cls)
            cls.instance.initialised = False
        return cls.instance

    def __init__(self, host, port, max_size = 10):
        if self.initialised == True:
            return

        self.host = host
        self.port = port
        
        self.available = asyncio.LifoQueue()
        self.semaphore = asyncio.Semaphore(max_size)
        self.initialised = True

    async def acquire(self):
        await self.semaphore.acquire()

        try:
            while not self.available.empty():
                reader, writer = self.available.get_nowait()

                if not writer.is_closing() and not reader.at_eof():
                    return reader, writer
                writer.close()

            return await asyncio.open_connection(self.host, self.port)

        except Exception as e:
            self.semaphore.release()
            raise

    async def release(self, reader, writer, reusable=True):
        if reusable and not writer.is_closing():
            await self.available.put((reader, writer))
        else:
            writer.close()
            try:
                await writer.wait_closed()
            except:
                pass
        self.semaphore.release()

    @asynccontextmanager
    async def connection(self):
        reader, writer = await self.acquire()
        state = {"reusable": False}
        try:
            yield reader, writer, state
        finally:
            await self.release(reader, writer, state["reusable"])

