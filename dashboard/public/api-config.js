(function () {
  var hostname = window.location.hostname;
  var isLocal = ["localhost", "127.0.0.1", "::1", "[::1]"].includes(hostname);
  var apiHost = hostname === "::1" ? "[::1]" : hostname;
  var requestedPort = new URLSearchParams(window.location.search).get("apiPort");
  var apiPort = requestedPort && /^\d+$/.test(requestedPort)
    && Number(requestedPort) >= 1 && Number(requestedPort) <= 65535
    ? Number(requestedPort)
    : null;

  if (apiPort !== null && isLocal) {
    window.GRANT_API_BASE = "http://" + apiHost + ":" + apiPort + "/api";
    return;
  }

  window.GRANT_API_BASE = window.location.origin
    ? window.location.origin + "/api"
    : (isLocal ? "http://" + apiHost + "/api" : "/api");
})();
