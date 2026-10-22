(function () {
  var hostname = window.location.hostname;
  var isLocal = ["localhost", "127.0.0.1", "::1"].includes(hostname);
  window.GRANT_API_BASE = isLocal
    ? "http://127.0.0.1:8000/api"
    : "/api";
})();
