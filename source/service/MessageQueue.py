import asyncio

from telethon.errors import FloodWaitError

from rich.markup import escape

from source.utils.Console import Terminal
from source.utils.Constants import CONNECTION_RETRY_DELAYS, MAX_FLOOD_WAIT_RETRIES

console = Terminal.console


class MessageQueue:
    """Rate-limited async queue for Telegram messages."""

    def __init__(self, max_concurrent=1, delay=1.0, forward_interval=0.0):
        """
        Args:
            max_concurrent: Max concurrent message forwarding (Telegram recommends 1-2 per second).
            delay: Delay in seconds between sending messages.
            forward_interval: Seconds to allow per forwarded message; an album
                of 5 takes 5 times as long. See `pace_forward`.
        """
        self.queue = asyncio.Queue()
        self.max_concurrent = max_concurrent
        self.delay = delay
        self.forward_interval = forward_interval
        self._next_forward_at = 0.0
        self.current_task = None
        self._workers = []
        self._running = False

    async def start(self):
        """Start the worker(s) to process the queue."""
        if self._running:
            return
        self._running = True
        for _ in range(self.max_concurrent):
            worker = asyncio.create_task(self._worker())
            self._workers.append(worker)

    async def stop(self):
        """Stop all workers gracefully."""
        self._running = False
        for worker in self._workers:
            worker.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()

    async def _worker(self):
        while self._running:
            got_item = False
            on_error = None
            try:
                func, args, *rest = await self.queue.get()
                on_error = rest[0] if rest else None
                got_item = True
                self.current_task = self._format_task_name(args)
                await self._run_with_flood_retry(func, args)
                await asyncio.sleep(self.delay)  # rate limit
            except asyncio.CancelledError:
                break
            except Exception as e:
                console.print(
                    f"[bold red]Queue Worker Error ({self.current_task}):[/bold red] {escape(str(e))}"
                )
                # Tell the caller the task was given up on, so it doesn't
                # record the message as forwarded.
                if on_error:
                    try:
                        on_error(e)
                    except Exception:
                        pass
            finally:
                if got_item:
                    self.queue.task_done()
                self.current_task = None

    async def pace_forward(self, count: int) -> None:
        """Wait until `count` more messages can be forwarded without reaching
        Telegram's hourly limit. The first forward after a quiet spell isn't
        delayed. Only forwards call this; deletions have no such limit."""
        now = asyncio.get_running_loop().time()
        start = max(now, self._next_forward_at)
        self._next_forward_at = start + count * self.forward_interval
        if start > now:
            await asyncio.sleep(start - now)

    async def _run_with_flood_retry(self, func, args):
        """Run a queued task, waiting out Telegram rate limits and short
        connection losses instead of dropping the task.

        Telethon already sleeps through short flood waits on its own
        (`flood_sleep_threshold`, 60s by default) and raises FloodWaitError
        for longer ones; without this the message would just be logged and
        lost.
        """
        flood_waits = 0
        connection_losses = 0
        while True:
            try:
                return await func(*args)
            except ConnectionError as e:
                # Telethon reconnects in the background; give it time.
                if connection_losses == len(CONNECTION_RETRY_DELAYS):
                    raise
                delay = CONNECTION_RETRY_DELAYS[connection_losses]
                connection_losses += 1
                console.print(
                    f"[bold yellow]Connection problem ({escape(str(e))}); retrying "
                    f"{self.current_task} in {delay}s[/bold yellow]"
                )
                await asyncio.sleep(delay)
            except FloodWaitError as e:
                if flood_waits == MAX_FLOOD_WAIT_RETRIES:
                    raise
                flood_waits += 1
                console.print(
                    f"[bold yellow]Rate limited by Telegram; waiting {e.seconds}s "
                    f"before retrying {self.current_task}[/bold yellow]"
                )
                await asyncio.sleep(e.seconds + 1)

    def _format_task_name(self, args):
        """Build a compact human-readable task label for queue status output."""
        if len(args) < 2:
            return "unknown"

        payload = args[1]
        if isinstance(payload, list):
            count = len(payload)
            first_id = getattr(payload[0], "id", "?") if payload else "?"
            return f"album(count={count}, first_id={first_id})"

        message_id = getattr(payload, "id", "?")
        chat_id = getattr(payload, "chat_id", "?")
        return f"message(chat={chat_id}, id={message_id})"

    async def put(self, item):
        """Add a function with args to the queue.
        Args:
            item: Tuple (function, args) or (function, args, on_error).
                `on_error(exception)` is called if the task fails for good.
        """
        await self.queue.put(item)
        await self.start()  # ensure the worker is running

    async def join(self):
        """Wait until every queued task has finished (successfully or not)."""
        await self.queue.join()

    def qsize(self):
        return self.queue.qsize()
