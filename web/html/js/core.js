(function () {
  const API = "/api";

  window.VulnShop = {
    API,
    getToken() {
      return localStorage.getItem("vs_token") || "";
    },
    setToken(t) {
      if (t) localStorage.setItem("vs_token", t);
      else localStorage.removeItem("vs_token");
    },
    async fetch(path, opts) {
      const headers = Object.assign({}, (opts && opts.headers) || {});
      const token = window.VulnShop.getToken();
      if (token && !headers.Authorization) headers.Authorization = "Bearer " + token;
      const r = await fetch(API + path, Object.assign({}, opts, { headers }));
      return r;
    },
    getRoleFromToken() {
      const token = window.VulnShop.getToken();
      if (!token) return null;
      try {
        const parts = token.split(".");
        if (parts.length < 2) return null;
        // JWT payload is base64url encoded.
        const payload = parts[1].replace(/-/g, "+").replace(/_/g, "/");
        const json = decodeURIComponent(
          atob(payload)
            .split("")
            .map(function (c) {
              return "%" + ("00" + c.charCodeAt(0).toString(16)).slice(-2);
            })
            .join("")
        );
        const obj = JSON.parse(json);
        return obj && obj.role ? String(obj.role) : null;
      } catch (e) {
        return null;
      }
    },
    renderNav() {
      const el = document.getElementById("nav-slot");
      if (!el) return;
      const authed = !!window.VulnShop.getToken();
      const role = window.VulnShop.getRoleFromToken();
      el.innerHTML = [
        '<a class="nav-link" href="/index.html">Catalog</a>',
        '<a class="nav-link" href="/cart.html">Cart</a>',
        authed
          ? '<a class="nav-link" href="/profile.html">Profile</a>'
          : '<a class="nav-link" href="/login.html">Sign in</a>',
        authed ? '<a class="nav-link" href="#" id="nav-logout">Sign out</a>' : "",
        authed && role === "admin"
          ? '<a class="nav-link nav-link--ghost" href="/admin.html">Admin</a>'
          : "",
      ]
        .filter(Boolean)
        .join(" ");
      const lo = document.getElementById("nav-logout");
      if (lo) {
        lo.addEventListener("click", async (e) => {
          e.preventDefault();
          await window.VulnShop.fetch("/logout", { method: "POST" });
          window.VulnShop.setToken("");
          location.href = "/login.html";
        });
      }
    },
  };
})();
