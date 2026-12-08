// „Als PDF herunterladen“ (1.35): Elite erzeugt die PDF auf dem Server
// (WeasyPrint) statt den Druckdialog zu öffnen. Der Browser schickt dafür eine
// Kopie der Seite, in der Diagramme, Karten und Bilder schon als Bilder
// (data-URIs) stecken; der Server lädt außer /static/ nichts nach.
(function () {
  var MAX_SIDE = 1600;   // größere Fotos werden für die PDF verkleinert
  var KEEP_BYTES = 400000;

  function blobToDataUrl(blob) {
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onload = function () { resolve(r.result); };
      r.onerror = reject;
      r.readAsDataURL(blob);
    });
  }

  function loadImage(src) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = reject;
      img.src = src;
    });
  }

  // Bild derselben Seite (mit Anmeldung) als data-URI, große Fotos verkleinert
  async function imageToDataUrl(src) {
    var res = await fetch(src, { credentials: "same-origin" });
    if (!res.ok) throw new Error(res.status);
    var blob = await res.blob();
    var url = await blobToDataUrl(blob);
    if (blob.size <= KEEP_BYTES || !/^image\/(jpeg|png|webp|heic|heif)/.test(blob.type)) return url;
    var img = await loadImage(url);
    var scale = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
    var c = document.createElement("canvas");
    c.width = Math.round(img.naturalWidth * scale);
    c.height = Math.round(img.naturalHeight * scale);
    var ctx = c.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.85);
  }

  // Leaflet-Karte als ein Bild: Kacheln, Punkte (SVG) und Cluster-Kreise
  async function mapToDataUrl(container) {
    var box = container.getBoundingClientRect();
    var ratio = 2;
    var c = document.createElement("canvas");
    c.width = Math.round(box.width * ratio);
    c.height = Math.round(box.height * ratio);
    var ctx = c.getContext("2d");
    ctx.scale(ratio, ratio);
    ctx.fillStyle = "#e9ecef";
    ctx.fillRect(0, 0, box.width, box.height);
    var tiles = Array.prototype.slice.call(container.querySelectorAll("img.leaflet-tile"));
    await Promise.all(tiles.map(async function (t) {
      var r = t.getBoundingClientRect();
      if (r.right < box.left || r.left > box.right || r.bottom < box.top || r.top > box.bottom) return;
      try {
        var res = await fetch(t.src, { mode: "cors", referrerPolicy: "strict-origin-when-cross-origin" });
        var bmp = await createImageBitmap(await res.blob());
        ctx.drawImage(bmp, r.left - box.left, r.top - box.top, r.width, r.height);
      } catch (e) { /* Kachel nicht ladbar: grauer Hintergrund bleibt */ }
    }));
    var svgs = container.querySelectorAll(".leaflet-overlay-pane svg");
    for (var i = 0; i < svgs.length; i++) {
      var s = svgs[i], r = s.getBoundingClientRect();
      var copy = s.cloneNode(true);
      copy.setAttribute("xmlns", "http://www.w3.org/2000/svg");
      copy.setAttribute("width", r.width);
      copy.setAttribute("height", r.height);
      try {
        var img = await loadImage("data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(copy)));
        ctx.drawImage(img, r.left - box.left, r.top - box.top, r.width, r.height);
      } catch (e) { /* ohne Punkte */ }
    }
    container.querySelectorAll(".marker-cluster").forEach(function (m) {
      var r = m.getBoundingClientRect();
      var inner = m.querySelector("div") || m;
      var x = r.left - box.left + r.width / 2, y = r.top - box.top + r.height / 2;
      ctx.beginPath();
      ctx.arc(x, y, r.width / 2, 0, 2 * Math.PI);
      ctx.fillStyle = getComputedStyle(m).backgroundColor || "rgba(181,226,140,0.6)";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(x, y, inner.getBoundingClientRect().width / 2, 0, 2 * Math.PI);
      ctx.fillStyle = getComputedStyle(inner).backgroundColor || "rgba(110,204,57,0.8)";
      ctx.fill();
      ctx.fillStyle = "#222";
      ctx.font = "bold 12px sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(m.textContent.trim(), x, y);
    });
    container.querySelectorAll(".leaflet-marker-icon:not(.marker-cluster)").forEach(function (m) {
      if (m.tagName !== "IMG" || !m.complete) return;
      var r = m.getBoundingClientRect();
      try { ctx.drawImage(m, r.left - box.left, r.top - box.top, r.width, r.height); } catch (e) { /* egal */ }
    });
    ctx.fillStyle = "rgba(255,255,255,0.8)";
    ctx.fillRect(box.width - 150, box.height - 16, 150, 16);
    ctx.fillStyle = "#333";
    ctx.font = "10px sans-serif";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    ctx.fillText("© OpenStreetMap-Mitwirkende", box.width - 4, box.height - 8);
    return c.toDataURL("image/png");
  }

  // Dateiname nur aus ASCII: manche Browser verwerfen sonst den Namen
  function fileName(title) {
    var map = { "ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss", "–": "-", "—": "-" };
    var t = (title || "Fire Elite").replace(/[äöüÄÖÜß–—]/g, function (c) { return map[c]; });
    return t.replace(/[^A-Za-z0-9 ._()-]+/g, "-").replace(/\s+/g, " ").replace(/-{2,}/g, "-").trim() + ".pdf";
  }

  async function buildHtml() {
    // Diagramme in Druckfarben zeichnen (charts.js hört auf beforeprint)
    window.dispatchEvent(new Event("beforeprint"));
    await new Promise(function (r) { setTimeout(r, 50); });
    try {
      var canvases = Array.prototype.map.call(document.querySelectorAll("canvas"), function (cv) {
        try { return { url: cv.toDataURL("image/png"), w: cv.getBoundingClientRect().width }; } catch (e) { return null; }
      });
      var maps = [];
      var mapEls = document.querySelectorAll(".leaflet-container");
      for (var i = 0; i < mapEls.length; i++) {
        try { maps.push(await mapToDataUrl(mapEls[i])); } catch (e) { maps.push(null); }
      }
      var doc = document.documentElement.cloneNode(true);
      doc.querySelectorAll("canvas").forEach(function (cv, i) {
        var c = canvases[i];
        if (!c) { cv.remove(); return; }
        var img = document.createElement("img");
        img.src = c.url;
        img.className = "pdf-chart";
        cv.replaceWith(img);
      });
      doc.querySelectorAll(".leaflet-container").forEach(function (m, i) {
        var img = document.createElement("img");
        img.className = "pdf-map";
        if (maps[i]) { img.src = maps[i]; m.replaceWith(img); } else { m.remove(); }
      });
      // Zugeklappte Bereiche bleiben zu (WeasyPrint würde sie sonst aufklappen)
      doc.querySelectorAll("details:not([open])").forEach(function (d) {
        Array.prototype.slice.call(d.childNodes).forEach(function (n) {
          if (!(n.tagName === "SUMMARY")) n.remove();
        });
      });
      doc.querySelectorAll("script, link[rel=manifest], link[rel=icon], link[rel=apple-touch-icon], .no-print, dialog").forEach(function (el) { el.remove(); });
      var imgs = Array.prototype.slice.call(doc.querySelectorAll("img"));
      await Promise.all(imgs.map(async function (img) {
        var src = img.getAttribute("src") || "";
        if (!src || src.indexOf("data:") === 0 || src.indexOf("/static/") === 0) return;
        try {
          var u = new URL(src, location.href);
          if (u.origin !== location.origin) { img.remove(); return; }
          img.setAttribute("src", await imageToDataUrl(u.href));
        } catch (e) { img.remove(); }
      }));
      // Formularwerte stehen nicht im DOM, für die PDF übernehmen
      doc.querySelectorAll("input").forEach(function (el) { el.setAttribute("value", el.value); });
      return "<!DOCTYPE html>\n" + doc.outerHTML;
    } finally {
      window.dispatchEvent(new Event("afterprint"));
    }
  }

  window.exportPdf = async function (btn) {
    var label = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "PDF wird erstellt …"; }
    try {
      var title = (btn && btn.dataset.pdfTitle) || document.title;
      var html = await buildHtml();
      var res = await fetch("/pdf", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ html: html, title: title }),
      });
      if (!res.ok) throw new Error(await res.text());
      var blob = await res.blob();
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = fileName(title);
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (e) {
      alert("Die PDF konnte nicht erstellt werden. Es öffnet sich stattdessen der Druckdialog.\n\n" + (e && e.message ? e.message.slice(0, 200) : ""));
      window.print();
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = label; }
    }
  };
})();
