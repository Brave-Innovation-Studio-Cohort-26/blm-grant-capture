(function () {
  var hostname = window.location.hostname;
  var isLocal = ["localhost", "127.0.0.1", "::1", "[::1]"].includes(hostname);
  var apiHost = hostname === "::1" ? "[::1]" : hostname;
  var requestedPort = new URLSearchParams(window.location.search).get("apiPort");
  var apiPort = requestedPort && /^\d+$/.test(requestedPort)
    && Number(requestedPort) >= 1 && Number(requestedPort) <= 65535
    ? Number(requestedPort)
    : 8010;
  window.GRANT_API_BASE = isLocal
    ? "https://" + apiHost + ":" + apiPort + "/api"
    : "/api";
})();
