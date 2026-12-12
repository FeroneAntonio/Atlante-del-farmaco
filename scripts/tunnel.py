#!/usr/bin/env python3
"""Collega Oracle Health senza esporre il listener pubblicamente."""
import argparse
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="Alias SSH autorizzato per il proprio account")
    parser.add_argument("--local-port", type=int, default=11521)
    parser.add_argument("--remote-port", type=int, default=11521)
    args = parser.parse_args()
    if args.host.startswith("-") or not (1024 <= args.local_port <= 65535):
        parser.error("Alias o porta locale non validi")
    if not 1024 <= args.remote_port <= 65535:
        parser.error("Porta remota non valida")
    subprocess.run([
        "ssh", "-N", "-o", "ExitOnForwardFailure=yes",
        "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
        "-L", f"127.0.0.1:{args.local_port}:127.0.0.1:{args.remote_port}",
        args.host,
    ], check=True)


if __name__ == "__main__":
    main()
