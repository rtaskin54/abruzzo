/*
 * Abruzzo — site geneli Alpine store'ları. base.html bu dosyayı Alpine'den
 * ÖNCE yükler; store'lar `alpine:init` olayında kaydedilir.
 *
 * Favori kalbi sözleşmesi (bkz. templates/partials/_fav_heart.html):
 *   $store.fav.has(id)     → ürün favoride mi
 *   $store.fav.toggle(id)  → ekle/çıkar
 *   $store.fav.count       → toplam favori sayısı (header rozeti)
 * Misafir: localStorage (`abruzzo_fav`). Üye: sunucu (`Favorite` tablosu).
 * Girişten sonra ilk açılışta misafir listesi bir kez sunucuya taşınır.
 * Yapılandırma base.html'deki `<script id="fav-config" type="application/json">`
 * öğesinden okunur.
 */
(function () {
  "use strict";

  var STORAGE_KEY = "abruzzo_fav";

  function readConfig() {
    var el = document.getElementById("fav-config");
    if (!el) return { auth: false, ids: [] };
    try {
      return JSON.parse(el.textContent);
    } catch (e) {
      return { auth: false, ids: [] };
    }
  }

  function readLocal() {
    try {
      var ids = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(ids) ? ids.map(String) : [];
    } catch (e) {
      return [];
    }
  }

  function post(url, body, contentType, csrf) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": contentType, "X-CSRFToken": csrf },
      body: body,
    });
  }

  document.addEventListener("alpine:init", function () {
    var cfg = readConfig();

    window.Alpine.store("ui", { menu: false });

    window.Alpine.store("fav", {
      auth: !!cfg.auth,
      ids: cfg.auth ? (cfg.ids || []).map(String) : readLocal(),

      get count() {
        return this.ids.length;
      },

      has: function (id) {
        return this.ids.indexOf(String(id)) !== -1;
      },

      toggle: function (id) {
        id = String(id);
        var adding = !this.has(id);
        this.ids = adding
          ? this.ids.concat([id])
          : this.ids.filter(function (x) { return x !== id; });
        if (!this.auth) {
          localStorage.setItem(STORAGE_KEY, JSON.stringify(this.ids));
          return;
        }
        var self = this;
        post(cfg.toggleUrl, "product_id=" + encodeURIComponent(id),
             "application/x-www-form-urlencoded", cfg.csrf)
          .then(function (res) {
            if (!res.ok) throw new Error(res.status);
          })
          .catch(function () {
            // geri al: sunucu kaydetmediyse arayüz yalan söylemesin
            self.ids = adding
              ? self.ids.filter(function (x) { return x !== id; })
              : self.ids.concat([id]);
          });
      },

      init: function () {
        if (!this.auth) return;
        var guest = readLocal();
        if (!guest.length) return;
        var self = this;
        post(cfg.syncUrl, JSON.stringify({ ids: guest }), "application/json", cfg.csrf)
          .then(function (res) {
            if (!res.ok) return;
            localStorage.removeItem(STORAGE_KEY);
            guest.forEach(function (id) {
              if (!self.has(id)) self.ids = self.ids.concat([id]);
            });
          })
          .catch(function () {});
      },
    });
  });
})();
