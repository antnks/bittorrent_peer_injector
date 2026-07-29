#!/usr/bin/env python3

import sys
import socket
import struct
import argparse
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote_to_bytes

# Tiny Bencode Implementation
def bencode(obj):
	"""Encodes Python objects to BitTorrent's Bencode format."""

	if isinstance(obj, int):
		return f"i{obj}e".encode('ascii')
	elif isinstance(obj, str):
		obj_bytes = obj.encode('utf-8')
		return f"{len(obj_bytes)}:".encode('ascii') + obj_bytes
	elif isinstance(obj, bytes):
		return f"{len(obj)}:".encode('ascii') + obj
	elif isinstance(obj, list):
		return b"l" + b"".join(bencode(x) for x in obj) + b"e"
	elif isinstance(obj, dict):
		# Bencode requires dictionary keys to be byte strings and sorted alphabetically
		items = []
		for k, v in obj.items():
			k_bytes = k.encode('utf-8') if isinstance(k, str) else k
			items.append((k_bytes, v))
		
		items.sort(key=lambda x: x[0])
		return b"d" + b"".join(bencode(k) + bencode(v) for k, v in items) + b"e"
	else:
		raise TypeError(f"Unsupported type for bencoding: {type(obj)}")

# Global state for peers
peers_compact = b""
peers_list = []

class TrackerHandler(BaseHTTPRequestHandler):

	def do_GET(self):
		parsed_path = urlparse(self.path)
		
		# Handle /scrape requests
		if parsed_path.path.endswith('scrape'):
			query_string = parsed_path.query
			info_hashes = []
			for param in query_string.split('&'):
				if param.startswith('info_hash='):
					val = param[10:]
					info_hashes.append(unquote_to_bytes(val))
			
			files = {}
			for ih in info_hashes:
				files[ih] = {
					"complete": len(peers_list), # Seeders
					"downloaded": 100,           # Total times downloaded
					"incomplete": 0              # Leechers
				}
			
			response = {"files": files}
			self._send_bencoded_response(response)
			return

		# Handle /announce requests
		elif parsed_path.path.endswith('announce'):
			query = parse_qs(parsed_path.query)
			is_compact = query.get('compact', ['0'])[0] == '1'

			response = {
				"interval": 1800,  
				"complete": len(peers_list),
				"incomplete": 0
			}

			if is_compact:
				response["peers"] = peers_compact
			else:
				response["peers"] = peers_list

			self._send_bencoded_response(response)
			return

		# Handle everything else (404)
		else:
			self.send_response(404)
			self.end_headers()
			self.wfile.write(b"Not Found")
			return

	def _send_bencoded_response(self, response_dict):
		"""Helper to send a bencoded dictionary as an HTTP response."""

		payload = bencode(response_dict)
		self.send_response(200)
		self.send_header("Content-Type", "text/plain")
		self.send_header("Content-Length", str(len(payload)))
		self.end_headers()
		self.wfile.write(payload)

	def log_message(self, format, *args):

		# NOTE: BaseHTTPRequestHandler also routes log_error() through here, and
		# that can happen *while* the request line is still being parsed - i.e.
		# before self.path and self.headers exist. Never assume they're set.
		path = getattr(self, 'path', None)
		headers = getattr(self, 'headers', None)

		timestamp = self.log_date_time_string()
		user_agent = headers.get('User-Agent', 'Unknown') if headers else 'Unknown'

		# Malformed / unparseable request: log the raw request line instead.
		if path is None:
			requestline = getattr(self, 'requestline', '') or '<none>'
			try:
				detail = format % args
			except Exception:
				detail = format
			print(f"[{timestamp}] {self.client_address[0]} bad request {requestline!r} "
			      f"({detail}) | UA: {user_agent}")
			return

		# Determine the endpoint hit
		endpoint = "unknown"
		if "announce" in path:
			endpoint = "/announce"
		elif "scrape" in path:
			endpoint = "/scrape"

		print(f"[{timestamp}] {self.client_address[0]} hit {endpoint} | UA: {user_agent}")


if __name__ == "__main__":

	parser = argparse.ArgumentParser(description="A simple fake BitTorrent tracker.")
	parser.add_argument('-b', '--bind', type=str, default='127.0.0.1', help='IP address to bind to (default: 127.0.0.1)')
	parser.add_argument('-p', '--port', type=int, default=8080, help='Port to listen on (default: 8080)')
	parser.add_argument('peers', nargs='+', help='One or more peers to serve, in IP:Port format (e.g., 1.2.3.4:12345)')
	
	args = parser.parse_args()

	# Parse command line arguments to populate peer lists
	for peer in args.peers:
		try:
			ip, port_str = peer.split(':')
			port = int(port_str)
			
			# 1. Build compact representation (4 bytes for IP, 2 bytes for Port)
			peers_compact += socket.inet_aton(ip) + struct.pack("!H", port)
			
			# 2. Build non-compact dictionary list
			peers_list.append({
				"ip": ip,
				"port": port
			})
			print(f"Registered fake peer: {ip}:{port}")
		except Exception as e:
			print(f"Failed to parse peer argument '{peer}': {e}")
			sys.exit(1)

	# Start the server
	server_address = (args.bind, args.port)
	httpd = HTTPServer(server_address, TrackerHandler)
	
	print(f"\nFake tracker listening on http://{args.bind}:{args.port}/announce")
	print(f"Fake tracker listening on http://{args.bind}:{args.port}/scrape")
	print("Press Ctrl+C to stop.")
	
	try:
		httpd.serve_forever()
	except KeyboardInterrupt:
		print("\nShutting down.")
		httpd.server_close()
