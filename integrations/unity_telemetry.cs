using System;
using System.Collections;
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

namespace LiteTelemetry
{
    [Serializable]
    public struct TelemetryEventDto
    {
        public string user_id;
        public string event_name;
        public long timestamp;
        public string props_json;
    }

    [Serializable]
    public struct TelemetryBatchDto
    {
        public string platform;
        public string app_version;
        public long sent_at;
        public List<TelemetryEventDto> events;
    }

    public class LiteTelemetryClient : MonoBehaviour
    {
        [SerializeField] private string endpointUrl = "http://127.0.0.1:8080/telemetry";
        [SerializeField] private string appVersion = "0.1.0";

        private readonly List<TelemetryEventDto> _buffer = new List<TelemetryEventDto>();

        public void Track(string userId, string eventName, string propsJson = "{}")
        {
            _buffer.Add(new TelemetryEventDto
            {
                user_id = userId,
                event_name = eventName,
                timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                props_json = propsJson
            });
        }

        public void Flush()
        {
            if (_buffer.Count == 0) return;
            StartCoroutine(SendBatchCoroutine());
        }

        private IEnumerator SendBatchCoroutine()
        {
            var batch = new TelemetryBatchDto
            {
                platform = "unity",
                app_version = appVersion,
                sent_at = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                events = new List<TelemetryEventDto>(_buffer)
            };
            _buffer.Clear();

            string json = JsonUtility.ToJson(batch);
            byte[] bodyRaw = Encoding.UTF8.GetBytes(json);

            using (var req = new UnityWebRequest(endpointUrl, UnityWebRequest.kHttpVerbPOST))
            {
                req.uploadHandler = new UploadHandlerRaw(bodyRaw);
                req.downloadHandler = new DownloadHandlerBuffer();
                req.SetRequestHeader("Content-Type", "application/json");
                yield return req.SendWebRequest();
            }
        }
    }
}
