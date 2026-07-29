# Bittorrent peer injector

## Problem

Some bittorrent clients don't support adding peers natively.

For example, Transmission: https://github.com/transmission/transmission/issues/808

To workaround this, we run a script, that acts as a localhost bittorrent tracker, but the only thing it does is: it always announces our peer for whatever request.

## Usage

```
python3 fake_tracker.py -p 1337 1.2.3.4:12345
```
(by default it only listens on 127.0.0.1)

Now add this additional url to your tracker list: `http://127.0.0.1:1337/announce`

After a peer has been successfully injected, the fake tracker script can be shut down.

## Go tracker-less!

Using this hack you can transfer data over bittorrent protocol without deploying a full-featured tracker or without using thirdparty trackers.
When creating a torrent, specify tracker URL as `http://127.0.0.1:1337/announce` and then simply inject a peer on the other side.

## About

The readme was written by a human (me).

The code was written by Gemini 3.1 Pro and reviewed/tested by a human (me).
