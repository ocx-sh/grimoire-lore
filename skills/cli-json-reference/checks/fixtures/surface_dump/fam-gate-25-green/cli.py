import argparse

parser = argparse.ArgumentParser(prog="mytool", description="Manage")
parser.add_argument("--format", choices=["plain", "json"], default="plain", help="Output format")
parser.add_argument("-v", "--verbose", action="count", help="More detail")
parser.add_argument("--color", action=argparse.BooleanOptionalAction, help="Colorize")
sub = parser.add_subparsers()
push = sub.add_parser("push", help="Push it", aliases=["p"])
push.add_argument("source", nargs="+", help="What to push")
group = push.add_mutually_exclusive_group()
group.add_argument("--fast", action="store_true")
group.add_argument("--slow", action="store_true")
