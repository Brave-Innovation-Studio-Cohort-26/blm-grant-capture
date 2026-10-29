(function () {
  var hostname = window.location.hostname;
  var isLocal = ["localhost", "127.0.0.1", "::1", "[::1]"].includes(hostname);
  var apiHost = hostname === "::1" ? "[::1]" : hostname;
  window.GRANT_API_BASE = isLocal
    ? "http://" + apiHost + ":8000/api"
    : "/api";
})();
