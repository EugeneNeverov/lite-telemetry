class_name LiteTelemetryClient
extends Node
## Batched event sender for lite-telemetry (Godot 4.x).
##
## Add this script to a Node (or register it as an autoload), start the server with
## `lite-telemetry-server`, then call track() from your game code.

signal batch_sent(event_count: int)
signal batch_failed(event_count: int)

@export var endpoint_url: String = "http://127.0.0.1:8080/telemetry"
@export var app_version: String = "0.1.0"
@export_range(1.0, 300.0) var flush_interval_sec: float = 15.0
## The oldest events are dropped above this limit, so a long offline session cannot grow forever.
@export var max_queue_size: int = 1000

var _queue: Array[Dictionary] = []
var _in_flight: Array[Dictionary] = []
var _http: HTTPRequest


func _ready() -> void:
	_http = HTTPRequest.new()
	_http.timeout = 10.0
	_http.request_completed.connect(_on_request_completed)
	add_child(_http)

	var timer := Timer.new()
	timer.wait_time = flush_interval_sec
	timer.autostart = true
	timer.timeout.connect(flush)
	add_child(timer)


## Example: track("player-1", "level_complete", {"step_id": "1", "duration_sec": 42})
func track(user_id: String, event_name: String, props: Dictionary = {}) -> void:
	(
		_queue
		. append(
			{
				"user_id": user_id,
				"event_name": event_name,
				"timestamp": int(Time.get_unix_time_from_system()),
				"props": props.duplicate(true),
			}
		)
	)
	_trim_queue()


## Sends everything in the queue. Events return to the queue if the request fails.
func flush() -> void:
	if _queue.is_empty() or not _in_flight.is_empty():
		return
	_in_flight = _queue
	_queue = []

	var body := (
		JSON
		. stringify(
			{
				"platform": "godot",
				"app_version": app_version,
				"sent_at": int(Time.get_unix_time_from_system()),
				"events": _in_flight,
			}
		)
	)
	var headers := PackedStringArray(["Content-Type: application/json"])
	if _http.request(endpoint_url, headers, HTTPClient.METHOD_POST, body) != OK:
		_restore_in_flight()


func _on_request_completed(
	result: int, response_code: int, _headers: PackedStringArray, _body: PackedByteArray
) -> void:
	if result == HTTPRequest.RESULT_SUCCESS and response_code == 200:
		var sent := _in_flight.size()
		_in_flight = []
		batch_sent.emit(sent)
	else:
		_restore_in_flight()


func _restore_in_flight() -> void:
	var failed := _in_flight.size()
	_in_flight.append_array(_queue)
	_queue = _in_flight
	_in_flight = []
	_trim_queue()
	batch_failed.emit(failed)


func _trim_queue() -> void:
	var overflow := _queue.size() - max_queue_size
	if overflow > 0:
		_queue = _queue.slice(overflow)
