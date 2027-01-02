import argparse
import sys
import webbrowser


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m py_lift.workbench", description="Try out what LiFT finds and counts in a text."
    )
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--no-browser", action="store_true", help="Do not open the page in the browser.")
    arguments = parser.parse_args()

    try:
        import cas_visualizer  # noqa: F401
    except ImportError:
        print('The workbench needs: pip install "lift-linguistic-features-py[workbench]"', file=sys.stderr)
        return 1
    from py_lift.workbench.server import create_server

    try:
        server = create_server(arguments.port)
    except OSError as error:
        print(f"Port {arguments.port} cannot be used ({error}). Choose another one with --port.", file=sys.stderr)
        return 1
    address = f"http://localhost:{server.server_port}"
    print(f"The workbench is running at {address} (stop with Ctrl+C)")
    if not arguments.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
