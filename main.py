from argparse import ArgumentParser
import aiohttp
import asyncio

from matter_server.client import MatterClient
from matter_server.client.models.node import MatterNode
from matter_server.common.models import EventType, MatterNodeEvent

class WakeArgs:
    def __init__(self, nodes: list[int], address: str, timeout: int):
        self.nodes = nodes
        self.address = address
        self.timeout = timeout


async def subscribe(client: MatterClient, node: MatterNode):
    node_event = asyncio.Event()

    def event_handler(event_type: EventType, event: MatterNodeEvent):
        print(f'Received {event_type} from node {node.node_id}')
        node_event.set()


    await client.ping_node(node.node_id)
    await client.node_diagnostics(node.node_id)

    client.subscribe_events(event_handler, EventType.NODE_EVENT, node.node_id)

    await node_event.wait()

async def wake_nodes(args: WakeArgs):
    async with aiohttp.ClientSession() as session: 
        client = MatterClient(args.address, session)

        await client.connect()

        init_ready = asyncio.Event()
        asyncio.create_task(
                _client_listen(client, init_ready)
        )
        await init_ready.wait()

        print("Connected to matter server")

        try:
            async with asyncio.timeout(args.timeout):
                async with asyncio.TaskGroup() as tg:
                    for node in client.get_nodes():
                        if node.node_id in args.nodes:
                            print(f'Waking node {node.node_id}')
                            tg.create_task(subscribe(client, node))
        except TimeoutError:
            print(f'No more events after {args.timeout}s')

async def _client_listen(client: MatterClient, init_ready: asyncio.Event) -> None:
    await client.start_listening(init_ready)


def get_args_from_command():
    parser = ArgumentParser(
        prog = "MatterWaker"
    )

    parser.add_argument(
        '--node',
        action="append",
        type=int,
        required=True
    )

    parser.add_argument(
        '--address',
        default="ws://192.168.0.1:5580/ws"
    )

    parser.add_argument(
        '--timeout',
        default=15,
        type=int
    )

    args = parser.parse_args()

    return WakeArgs(args.node, args.address, args.timeout)

def main():
    asyncio.run(wake_nodes(get_args_from_command()))

if __name__ == "__main__":
    main()
