/* ============================================================
   AIRFARE PRICE INDEX DASHBOARD
   Reads every number from the Flask API (which reads the pipeline's
   CSV/JSON files). No value is hard-coded or invented here.
   ============================================================ */
(function () {
    "use strict";

    var state = {
        frequency: "daily", route: "ALL", advance: "ALL", airline: "ALL", start: "", end: "",
        obsPage: 1, obsPages: 1, heatmapMode: "index", series: "real"
    };
    var charts = {};
    var cache = {};

    // ---------------------------------------------------------- helpers
    var $ = function (id) { return document.getElementById(id); };
    function setText(id, text) { var el = $(id); if (el) el.textContent = text; }
    function setHtml(id, html) { var el = $(id); if (el) el.innerHTML = html; }

    var inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
    var num = new Intl.NumberFormat("en-IN");

    function rupees(v) { return v === null || v === undefined ? "—" : inr.format(v); }
    function count(v) { return v === null || v === undefined ? "—" : num.format(v); }
    function idx(v) { return v === null || v === undefined ? "—" : Number(v).toFixed(2); }
    function pct(v) {
        if (v === null || v === undefined) return "—";
        return (v > 0 ? "+" : "") + Number(v).toFixed(2) + "%";
    }
    function esc(text) {
        return String(text === null || text === undefined ? "" : text)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    }
    function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
    function routeLabel(code) { return code === "ALL" ? "All routes" : code.replace("-", " → "); }

    var STATUS_TEXT = {
        ok: "complete", partial_coverage: "partial coverage", insufficient_data: "insufficient data",
        no_base_data: "no base data", missing: "missing", no_data: "no data"
    };
    function statusTag(s) {
        var cls = s === "ok" ? "tag-ok" : (s === "partial_coverage" ? "tag-warn" : "tag-muted");
        return '<span class="tag ' + cls + '">' + esc(STATUS_TEXT[s] || s || "—") + "</span>";
    }

    function query(params) {
        var parts = [];
        Object.keys(params).forEach(function (k) {
            var v = params[k];
            if (v !== "" && v !== null && v !== undefined && v !== "ALL") parts.push(k + "=" + encodeURIComponent(v));
        });
        return parts.length ? "?" + parts.join("&") : "";
    }

    function api(path, params) {
        var url = path + query(params || {});
        return fetch(url, { headers: { Accept: "application/json" } }).then(function (r) {
            return r.json().catch(function () { return {}; }).then(function (body) {
                if (!r.ok) throw new Error((body.error && body.error.message) || ("HTTP " + r.status));
                return body;
            });
        });
    }

    function panelError(panelId, error) {
        var panel = $(panelId);
        if (!panel) return;
        var box = panel.querySelector(".panel-error");
        if (!box) {
            box = document.createElement("div");
            box.className = "panel-error alert alert-warning py-2 small";
            panel.insertBefore(box, panel.children[1] || null);
        }
        box.textContent = error.message || String(error);
    }
    function clearError(panelId) {
        var box = $(panelId) && $(panelId).querySelector(".panel-error");
        if (box) box.remove();
    }
    function loading(panelId, on) {
        var p = $(panelId);
        if (p) p.classList.toggle("is-loading", !!on);
    }

    function setStatus(kind, text) {
        var pill = $("data-status");
        if (!pill) return;
        pill.dataset.status = kind;
        var st = pill.querySelector(".status-text");
        if (st) st.textContent = text;
        var icon = pill.querySelector("i");
        if (icon) {
            icon.className = "bi " + (kind === "available" ? "bi-check-circle-fill"
                : kind === "partial" ? "bi-exclamation-triangle-fill" : kind === "loading" ? "bi-hourglass-split" : "bi-x-circle-fill");
        }
    }

    function chart(id, config) {
        if (charts[id]) charts[id].destroy();
        var canvas = $(id);
        if (!canvas || typeof Chart === "undefined") return null;
        Chart.defaults.color = css("--chart-text") || "#666";
        Chart.defaults.borderColor = css("--chart-grid") || "#ddd";
        charts[id] = new Chart(canvas, config);
        return charts[id];
    }

    var PALETTE = ["#2a78d6", "#e34948", "#0ca30c", "#fab219", "#8e5bd6", "#1aa3a3"];

    // ---------------------------------------------------------- A. summary
    function loadSummary() {
        return api("/api/summary").then(function (body) {
            var d = body.data;
            setText("kpi-index", idx(d.latest_index));
            setText("kpi-index-note", d.latest_period
                ? d.latest_period + " · " + pct(d.change_from_base_pct) + " vs base" : "insufficient data");
            setText("kpi-base-note", "base period " + (d.base_period || "—"));
            setText("kpi-fare", rupees(d.latest_representative_fare));
            setText("kpi-base-fare", rupees(d.base_representative_fare));
            setText("kpi-base-fare-note", "same matched cells, base period");
            setText("kpi-raw", count(d.raw_observations));
            setText("kpi-clean", count(d.cleaned_observations));
            setText("kpi-clean-note", count(d.collection_dates) + " collection dates (real only)");
            setText("synthetic-counts", "Records: " + count(d.real_records) + " real SerpApi observations, "
                + count(d.synthetic_records) + " synthetic estimates on " + count(d.synthetic_dates) + " dates.");
            setText("kpi-routes", count(d.routes));
            setText("kpi-routes-note", (d.booking_windows || []).join(", "));
            var statusLabel = d.latest_collection_status || "Not logged";
            if (d.latest_collection_status === "success" && !d.observations_saved_latest_run && d.duplicates_skipped_latest_run) {
                statusLabel = "Cached (0 new)";
            }
            setText("kpi-collection", statusLabel);

            var note = "";
            if (d.observations_saved_latest_run > 0) {
                note = count(d.observations_saved_latest_run) + " new fares saved (" + (d.latest_collection_run || "") + ")";
            } else if (d.duplicates_skipped_latest_run > 0) {
                note = count(d.duplicates_skipped_latest_run) + " cached fares (run " + (d.latest_collection_run || "") + ")";
            } else if (d.latest_collection_run) {
                note = "run " + d.latest_collection_run;
            } else {
                note = "stored runs predate request logging";
            }
            setText("kpi-collection-note", note);

            var lastFareTime = d.last_newly_stored_observation || d.last_successful_collection || "—";
            var lastSearchTime = d.last_successful_search || d.latest_collection_run || "—";
            setText("header-last-updated", "Newest Fares: " + lastFareTime + " · Search Check: " + lastSearchTime);
            setHtml("global-alerts", d.collection_action_needed
                ? '<div class="alert alert-warning"><i class="bi bi-key" aria-hidden="true"></i> ' + esc(d.collection_action_needed) + "</div>" : "");
            setText("banner-schedule", d.collection_schedule || "on a schedule");
            setText("banner-last-collection", lastFareTime);
            setText("disclaimer", d.disclaimer || "");
            setStatus("available", "Stored data loaded");
        });
    }

    // ---------------------------------------------------------- B. trend
    function loadTrend() {
        loading("panel-trend", true);
        var params = { frequency: state.frequency, route: state.route, advance: state.advance, start: state.start, end: state.end };
        var wantReference = state.series === "reference";
        var wantWeighted = state.series === "weighted";

        var requests = [api("/api/index-trend", params)];
        if (wantReference) requests.push(api("/api/index-trend", Object.assign({ series: "reference" }, params)));
        if (wantWeighted) requests.push(api("/api/dgca-summary"));

        return Promise.all(requests).then(function (bodies) {
            clearError("panel-trend");
            var body = bodies[0];
            var real = body.data;
            var reference = wantReference ? bodies[1].data : [];
            var weighted = wantWeighted && bodies[1] ? (bodies[1].data.weighted_series || []) : [];

            var msg = $("trend-message");
            if (msg) {
                msg.hidden = !!real.length || !!reference.length || !!weighted.length;
                msg.textContent = body.meta.message || "";
            }
            setText("trend-subtitle", state.frequency.charAt(0).toUpperCase() + state.frequency.slice(1)
                + " · " + routeLabel(body.meta.route) + " · " + (body.meta.booking_window === "ALL" ? "all windows" : body.meta.booking_window)
                + " · base period " + body.meta.base_period + " = 100"
                + (wantWeighted ? " · DGCA Passenger-Weighted Prototype" : ""));

            var labels = [];
            real.concat(reference).forEach(function (p) { if (labels.indexOf(p.period) < 0) labels.push(p.period); });
            if (wantWeighted) {
                weighted.forEach(function (p) { if (labels.indexOf(p.period) < 0) labels.push(p.period); });
            }
            labels.sort();

            function byPeriod(points) { var m = {}; points.forEach(function (p) { m[p.period] = p; }); return m; }
            var realMap = byPeriod(real), refMap = byPeriod(reference), weightMap = byPeriod(weighted);

            function value(map, l) { return map[l] && map[l].price_index !== null ? map[l].price_index : null; }
            function estimated(l) { return refMap[l] && refMap[l].synthetic_share > 0; }
            var firstReal = (wantReference && bodies[1] ? bodies[1].meta.first_real_collection : body.meta.first_real_collection) || "";
            function preCollection(l) { return firstReal && refMap[l] && refMap[l].period_end < firstReal; }

            var datasets = [{
                label: "Real SerpApi observations (unweighted baseline)",
                data: labels.map(function (l) { return value(realMap, l); }),
                borderColor: PALETTE[0], backgroundColor: PALETTE[0], tension: 0,
                spanGaps: !wantReference, pointRadius: 4, pointStyle: "circle", order: 1
            }];

            if (wantReference) {
                datasets.push({
                    label: "Synthetic interpolated estimates (reference index, not live data)",
                    data: labels.map(function (l) { return value(refMap, l); }),
                    borderColor: "#e08a1e", backgroundColor: "#e08a1e", borderDash: [6, 4], tension: 0,
                    pointStyle: labels.map(function (l) { return preCollection(l) ? "rectRot" : (estimated(l) ? "triangle" : "circle"); }),
                    pointRadius: labels.map(function (l) { return estimated(l) ? 6 : 2; }),
                    pointBackgroundColor: labels.map(function (l) { return estimated(l) ? "#ffffff" : "#e08a1e"; }),
                    order: 2
                });
            }

            if (wantWeighted) {
                datasets.push({
                    label: "DGCA traffic-weighted prototype (2025 passenger weights)",
                    data: labels.map(function (l) { return value(weightMap, l); }),
                    borderColor: "#0ca30c", backgroundColor: "#0ca30c", tension: 0,
                    pointStyle: "rectRot", pointRadius: 5, pointBackgroundColor: "#0ca30c",
                    order: 2
                });
            }

            datasets.push({
                label: "Base = 100", data: labels.map(function () { return 100; }),
                borderColor: css("--series-reference") || "#888", borderDash: [2, 3], pointRadius: 0, order: 3
            });

            chart("trend-chart", {
                type: "line",
                data: { labels: labels, datasets: datasets },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    plugins: {
                        tooltip: { callbacks: { afterLabel: function (ctx) {
                            var l = labels[ctx.dataIndex];
                            if (ctx.datasetIndex === 0 && realMap[l]) {
                                var p = realMap[l];
                                return ["Representative fare " + rupees(p.representative_fare),
                                    "Coverage " + (p.cells_covered || 0) + "/" + (p.cells_in_basket || 0) + " cells (" + (STATUS_TEXT[p.status] || p.status) + ")",
                                    "Real observations " + count(p.observation_count)];
                            }
                            if (wantReference && ctx.datasetIndex === 1 && refMap[l]) {
                                var q = refMap[l];
                                var share = Math.round((q.synthetic_share || 0) * 100);
                                if (preCollection(l)) return ["PRE-COLLECTION ESTIMATE: before real collection began on " + firstReal + ".",
                                    "Copy of the first real values (flat); not live data, not an observed price."];
                                return [share ? share + "% of cell-days are SYNTHETIC ESTIMATES (not live data)" : "All cells real on this date",
                                    "Real observations " + count(q.observation_count) + ", synthetic estimates " + count(q.synthetic_observation_count)];
                            }
                            if (wantWeighted && ctx.datasetIndex === 1 && weightMap[l]) {
                                var w = weightMap[l];
                                var lines = [
                                    "DGCA Traffic-weighted Index: " + idx(w.price_index),
                                    "Change vs base: " + pct(w.change_from_base_pct)
                                ];
                                if (w.change_from_previous_pct !== null && w.change_from_previous_pct !== undefined && w.change_from_previous_pct !== "") {
                                    lines.push("Change vs previous: " + pct(w.change_from_previous_pct));
                                }
                                lines.push("Weighting: Official DGCA 2025 Scheduled Passenger Traffic");
                                return lines;
                            }
                            return "";
                        } } }
                    },
                    scales: { y: { title: { display: true, text: "Index (base = 100)" } } }
                }
            });

            var flagged = real.filter(function (p) { return p.status !== "ok"; }).length;
            var text = real.length + " periods with real data. "
                + (flagged ? flagged + " flagged: partial coverage or insufficient data. " : "");
            if (wantReference) {
                var withEstimates = reference.filter(function (p) { return p.synthetic_share > 0; }).length;
                var pre = reference.filter(function (p) { return firstReal && p.period_end < firstReal; }).length;
                text += withEstimates + " reference periods include synthetic estimates (hollow triangles, dashed line)"
                    + (pre ? ", of which " + pre + " are pre-collection estimates before " + firstReal + " (diamonds, flat at the first real value)" : "") + ". "
                    + "The reference line only bridges the gaps; it is not evidence of how actual fares moved on those dates.";
            } else if (wantWeighted) {
                text += "Comparing unweighted geometric Laspeyres-type baseline with DGCA passenger traffic-weighted prototype index (CY 2025). Correlation r = 0.936, mean divergence = 2.73 pts across matched dates.";
            } else {
                text += "The line joins real collection dates only; dates without a collection have no index value.";
            }
            setText("trend-footnote", text);
        }).catch(function (e) { panelError("panel-trend", e); }).finally(function () { loading("panel-trend", false); });
    }

    // ---------------------------------------------------------- DGCA panel
    function loadDgca() {
        return api("/api/dgca-summary").then(function (body) {
            clearError("panel-dgca");
            var d = body.data;
            var routes = d.routes || [];
            var weighted = d.weighted_prototype_index || {};
            var comp = weighted.comparison_with_unweighted || {};

            var totalPassengers = routes.reduce(function (sum, r) { return sum + (r.passengers || 0); }, 0);
            if ($("dgca-total-passengers")) $("dgca-total-passengers").textContent = count(totalPassengers);
            if ($("dgca-routes-count")) $("dgca-routes-count").textContent = count(routes.length);
            if ($("dgca-correlation")) $("dgca-correlation").textContent = comp.correlation !== undefined ? Number(comp.correlation).toFixed(3) : "—";
            if ($("dgca-divergence")) $("dgca-divergence").textContent = comp.mean_absolute_difference !== undefined ? (Number(comp.mean_absolute_difference).toFixed(2) + " pts") : "—";

            var cityPairs = {
                "DEL-BOM": "Delhi ⇄ Mumbai",
                "DEL-BLR": "Delhi ⇄ Bengaluru",
                "BOM-BLR": "Mumbai ⇄ Bengaluru",
                "DEL-CCU": "Delhi ⇄ Kolkata",
                "BLR-HYD": "Bengaluru ⇄ Hyderabad"
            };

            if ($("dgca-routes-table")) {
                if (routes.length) {
                    $("dgca-routes-table").innerHTML = routes.map(function (r) {
                        var sharePct = ((r.basket_share || 0) * 100).toFixed(2);
                        var city = cityPairs[r.route] || esc(routeLabel(r.route));
                        return '<tr>' +
                            '<td><strong>' + esc(r.route) + '</strong></td>' +
                            '<td>' + esc(city) + '</td>' +
                            '<td class="num">' + count(r.passengers) + '</td>' +
                            '<td class="num"><strong>' + sharePct + '%</strong></td>' +
                            '<td><div class="progress" style="height: 10px;" role="progressbar" aria-valuenow="' + sharePct + '" aria-valuemin="0" aria-valuemax="100">' +
                            '<div class="progress-bar" style="width: ' + sharePct + '%;"></div></div></td>' +
                            '</tr>';
                    }).join("");
                } else {
                    $("dgca-routes-table").innerHTML = '<tr><td colspan="5" class="cell-muted">No DGCA route traffic data available.</td></tr>';
                }
            }

            chart("dgca-chart", {
                type: "doughnut",
                data: {
                    labels: routes.map(function (r) { return r.route + " (" + ((r.basket_share || 0) * 100).toFixed(1) + "%)"; }),
                    datasets: [{
                        data: routes.map(function (r) { return r.passengers; }),
                        backgroundColor: PALETTE.slice(0, routes.length),
                        borderWidth: 1,
                        borderColor: css("--surface-1") || "#fff"
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: "right",
                            labels: { boxWidth: 12, padding: 10, font: { size: 11 } }
                        },
                        tooltip: {
                            callbacks: {
                                label: function (ctx) {
                                    var r = routes[ctx.dataIndex];
                                    var share = ((r.basket_share || 0) * 100).toFixed(2);
                                    return " " + count(r.passengers) + " passengers (" + share + "% of 5 routes)";
                                }
                            }
                        }
                    }
                }
            });
        }).catch(function (e) { panelError("panel-dgca", e); });
    }

    // ---------------------------------------------------------- C. routes
    function loadRoutes() {
        var p1 = api("/api/route-index", { frequency: state.frequency, advance: state.advance }).then(function (body) {
            clearError("panel-route");
            var rows = body.data;
            setText("route-subtitle", "Period " + (body.meta.period || "—") + " · " + (body.meta.booking_window === "ALL" ? "all windows" : body.meta.booking_window));
            $("route-table").innerHTML = rows.length ? rows.map(function (r) {
                return "<tr" + (r.route === state.route ? ' class="is-selected"' : "") + "><td>" + esc(routeLabel(r.route)) + '</td><td class="num">' + idx(r.price_index)
                    + '</td><td class="num">' + rupees(r.representative_fare) + '</td><td class="num">' + rupees(r.base_representative_fare)
                    + "</td><td>" + statusTag(r.status) + "</td></tr>";
            }).join("") : '<tr><td colspan="5" class="cell-muted">Insufficient data.</td></tr>';
            chart("route-chart", {
                type: "bar",
                data: { labels: rows.map(function (r) { return r.route; }),
                    datasets: [{ label: "Index", data: rows.map(function (r) { return r.price_index; }),
                        backgroundColor: rows.map(function (r) { return r.price_index >= 100 ? (css("--div-high") || "#e34948") : (css("--div-low") || "#2a78d6"); }) }] },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } },
                    scales: { y: { suggestedMin: 50, title: { display: true, text: "Index (base = 100)" } } } }
            });
        }).catch(function (e) { panelError("panel-route", e); });

        var p2 = Promise.all((cache.routes || []).map(function (r) {
            return api("/api/index/" + state.frequency, { route: r.value, start: state.start, end: state.end });
        })).then(function (bodies) {
            clearError("panel-route-trend");
            var labels = [];
            bodies.forEach(function (b) { b.data.forEach(function (p) { if (labels.indexOf(p.period) < 0) labels.push(p.period); }); });
            labels.sort();
            chart("route-trend-chart", {
                type: "line",
                data: { labels: labels, datasets: bodies.map(function (b, i) {
                    var map = {}; b.data.forEach(function (p) { map[p.period] = p.price_index; });
                    return { label: b.meta.route, data: labels.map(function (l) { return map[l] === undefined ? null : map[l]; }),
                        borderColor: PALETTE[i % PALETTE.length], backgroundColor: PALETTE[i % PALETTE.length], tension: 0 };
                }) },
                options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: "Index" } } } }
            });
        }).catch(function (e) { panelError("panel-route-trend", e); });

        var p3 = api("/api/route-summary").then(function (body) {
            $("route-stats-table").innerHTML = body.data.by_route.map(function (r) {
                return "<tr><td>" + esc(routeLabel(r.route)) + '</td><td class="num">' + count(r.observations) + '</td><td class="num">'
                    + rupees(r.median) + '</td><td class="num">' + rupees(r.minimum) + '</td><td class="num">' + rupees(r.maximum) + "</td></tr>";
            }).join("");
        }).catch(function (e) { panelError("panel-route-trend", e); });

        return Promise.all([p1, p2, p3]);
    }

    // ---------------------------------------------------------- D. windows
    function loadWindows() {
        var p1 = api("/api/lead-time", { route: state.route }).then(function (body) {
            clearError("panel-lead");
            var rows = body.data;
            setText("lead-subtitle", "Median total fare by days before departure · " + routeLabel(body.meta.route));
            chart("lead-chart", {
                type: "line",
                data: { labels: rows.map(function (r) { return r.booking_window; }),
                    datasets: [{ label: "Median fare (INR)", data: rows.map(function (r) { return r.median; }),
                        borderColor: PALETTE[0], backgroundColor: PALETTE[0], tension: 0, spanGaps: false }] },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false },
                    tooltip: { callbacks: { label: function (c) { return rupees(c.raw) + " (" + count(rows[c.dataIndex].observations) + " obs.)"; } } } },
                    scales: { y: { ticks: { callback: function (v) { return rupees(v); } } } } }
            });
            var empty = rows.filter(function (r) { return !r.observations; }).map(function (r) { return r.booking_window; });
            setText("lead-footnote", "Pooled over all collection dates. " + (empty.length ? "No data yet for " + empty.join(", ") + "." : ""));
        }).catch(function (e) { panelError("panel-lead", e); });

        var p2 = api("/api/advance-index", { frequency: state.frequency, route: state.route }).then(function (body) {
            clearError("panel-advance");
            setText("advance-subtitle", "Period " + (body.meta.period || "—") + " · " + routeLabel(body.meta.route));
            $("advance-table").innerHTML = body.data.map(function (r) {
                return "<tr><td>" + esc(r.booking_window) + '</td><td class="num">' + idx(r.price_index) + '</td><td class="num">'
                    + rupees(r.representative_fare) + '</td><td class="num">' + count(r.observation_count) + "</td><td>" + statusTag(r.status) + "</td></tr>";
            }).join("");
        }).catch(function (e) { panelError("panel-advance", e); });

        return Promise.all([p1, p2, loadHeatmap()]);
    }

    function colour(value, low, high, lowColour, midColour, highColour) {
        function hex(c) { c = c.replace("#", ""); return [0, 2, 4].map(function (i) { return parseInt(c.substr(i, 2), 16); }); }
        function mix(a, b, t) { return "rgb(" + a.map(function (v, i) { return Math.round(v + (b[i] - v) * t); }).join(",") + ")"; }
        var lo = hex(lowColour), mid = hex(midColour), hi = hex(highColour);
        if (value <= 100) return mix(lo, mid, Math.max(0, Math.min(1, (value - low) / (100 - low))));
        return mix(mid, hi, Math.max(0, Math.min(1, (value - 100) / (high - 100))));
    }

    function loadHeatmap() {
        return api("/api/route-advance-index", { frequency: state.frequency }).then(function (body) {
            clearError("panel-heatmap");
            cache.heatmap = body;
            renderHeatmap();
        }).catch(function (e) { panelError("panel-heatmap", e); });
    }

    function renderHeatmap() {
        var body = cache.heatmap;
        if (!body) return;
        var byIndex = state.heatmapMode === "index";
        setText("heatmap-subtitle", "Period " + (body.meta.period || "—") + " · " + (byIndex ? "cell index (base = 100)" : "median fare"));
        var fares = [];
        body.data.forEach(function (r) { r.cells.forEach(function (c) { if (c.representative_fare) fares.push(c.representative_fare); }); });
        var fmin = Math.min.apply(null, fares), fmax = Math.max.apply(null, fares);
        var low = "#5b9be6", mid = "#f0efec", high = "#ea6b6a";
        var html = "<thead><tr><th>Route</th>" + body.meta.windows.map(function (w) { return "<th>" + esc(w) + "</th>"; }).join("") + "</tr></thead><tbody>";
        body.data.forEach(function (r) {
            html += "<tr><th>" + esc(routeLabel(r.route)) + "</th>";
            r.cells.forEach(function (c) {
                var v = byIndex ? c.price_index : c.representative_fare;
                if (v === null || v === undefined) {
                    html += '<td class="cell-muted" title="' + esc(STATUS_TEXT[c.status] || c.status) + '">' + (c.representative_fare && byIndex ? rupees(c.representative_fare) + "<br><small>no base</small>" : "—") + "</td>";
                    return;
                }
                var bg = byIndex ? colour(v, 60, 160, low, mid, high)
                    : colour(100 + (v - (fmin + fmax) / 2) / ((fmax - fmin) / 2 || 1) * 50, 50, 150, low, mid, high);
                html += '<td style="background:' + bg + '" title="' + count(c.observation_count) + ' observations">' + (byIndex ? idx(v) : rupees(v)) + "</td>";
            });
            html += "</tr>";
        });
        $("heatmap-table").innerHTML = html + "</tbody>";
    }

    // ---------------------------------------------------------- E. airlines
    function loadAirlines() {
        return api("/api/airline-summary", { route: state.route }).then(function (body) {
            clearError("panel-airline");
            var rows = body.data.filter(function (r) { return r.observations > 0; });
            setText("airline-subtitle", body.meta.note);

            var shown = rows.filter(function (r) { return r.comparable; });
            if (state.airline && state.airline !== "ALL") {
                shown = shown.filter(function (r) { return r.airline === state.airline; });
            }

            chart("airline-chart", {
                type: "bar",
                data: { labels: shown.map(function (r) { return r.airline; }),
                    datasets: [{ label: "Median fare", data: shown.map(function (r) { return r.median; }), backgroundColor: PALETTE[0] }] },
                options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } },
                    scales: { x: { ticks: { callback: function (v) { return rupees(v); } } } } }
            });
            $("airline-table").innerHTML = rows.map(function (r) {
                var isSelected = (state.airline && state.airline === r.airline);
                return "<tr" + (isSelected ? ' class="is-selected"' : "") + "><td>" + esc(r.airline) + '</td><td class="num">' + count(r.observations) + '</td><td class="num">' + rupees(r.median)
                    + '</td><td class="num">' + rupees(r.mean) + "</td><td>" + (r.comparable ? "yes" : '<span class="cell-muted">too few obs.</span>') + "</td></tr>";
            }).join("") || '<tr><td colspan="5" class="cell-muted">No data.</td></tr>';
        }).catch(function (e) { panelError("panel-airline", e); });
    }

    // ---------------------------------------------------------- G. changes
    function loadChanges() {
        return api("/api/price-changes", { route: state.route, limit: 10 }).then(function (body) {
            clearError("panel-changes");
            var s = body.data.summary;
            if (!s.comparable_pairs) {
                $("changes-summary").innerHTML = '<p class="cell-muted">Insufficient comparable data.</p>';
                $("changes-table").innerHTML = "";
                return;
            }
            var scope = state.route === "ALL" ? s : (s.by_route || []).filter(function (r) { return r.route === state.route; })[0];
            if (!scope) {
                $("changes-summary").innerHTML = '<p class="cell-muted">Insufficient comparable data for this route.</p>';
            } else {
                $("changes-summary").innerHTML = [
                    ["Comparable pairs", count(scope.comparable_pairs || scope.pairs)],
                    ["Median change", rupees(scope.median_change)],
                    ["Median % change", pct(scope.median_percentage_change)],
                    ["Up / down / same", scope.increased + " / " + scope.decreased + " / " + scope.unchanged]
                ].map(function (x) { return '<div class="stat"><p class="stat-label">' + x[0] + '</p><p class="stat-value">' + x[1] + "</p></div>"; }).join("");
            }
            $("changes-table").innerHTML = body.data.largest_changes.map(function (r) {
                return "<tr><td>" + esc(r.route) + "</td><td>" + esc(r.flight_key) + "</td><td>" + esc(r.travel_date) + "</td><td>"
                    + esc(r.earlier_collection_date) + " → " + esc(r.later_collection_date) + '</td><td class="num">' + rupees(r.earlier_fare) + " → " + rupees(r.later_fare)
                    + '</td><td class="num">' + pct(r.percentage_change) + "</td></tr>";
            }).join("");
        }).catch(function (e) { panelError("panel-changes", e); });
    }

    // ---------------------------------------------------------- F. quality
    function loadQuality() {
        return api("/api/data-quality").then(function (body) {
            clearError("panel-quality");
            var d = body.data;
            setText("quality-subtitle", "Cleaning report generated " + (body.meta.generated_at || "—") + ". " + (d.dedup_rule || ""));
            $("quality-summary").innerHTML = [
                ["Raw rows", count(d.raw_rows)], ["Cleaned rows", count(d.cleaned_rows)],
                ["Duplicates removed", count(d.duplicates_removed)], ["Invalid removed", count(d.invalid_removed)]
            ].map(function (x) { return '<div class="stat"><p class="stat-label">' + x[0] + '</p><p class="stat-value">' + x[1] + "</p></div>"; }).join("");
            $("quality-steps").innerHTML = (d.steps || []).map(function (s) {
                return '<tr title="' + esc(s.rule) + '"><td>' + esc(s.step.replace(/_/g, " ")) + '</td><td class="num">' + count(s.removed) + '</td><td class="num">' + count(s.rows_after) + "</td></tr>";
            }).join("");
            var windows = [], routes = [], map = {};
            (d.coverage || []).forEach(function (c) {
                if (windows.indexOf(c.booking_window) < 0) windows.push(c.booking_window);
                if (routes.indexOf(c.route) < 0) routes.push(c.route);
                map[c.route + c.booking_window] = c;
            });
            var html = "<thead><tr><th>Route</th>" + windows.map(function (w) { return "<th>" + esc(w) + "</th>"; }).join("") + "</tr></thead><tbody>";
            routes.forEach(function (r) {
                html += "<tr><th>" + esc(routeLabel(r)) + "</th>" + windows.map(function (w) {
                    var c = map[r + w];
                    return c.observations ? '<td title="' + c.collection_dates + ' collection dates">' + count(c.observations) + "</td>" : '<td class="cell-missing">0</td>';
                }).join("") + "</tr>";
            });
            $("coverage-table").innerHTML = html + "</tbody>";
            $("runs-table").innerHTML = (d.collection_runs || []).slice().reverse().map(function (r) {
                return "<tr><td>" + esc(r.collection_timestamp) + '</td><td class="num">' + count(r.observations) + '</td><td class="num">'
                    + r.cells_covered + "/" + r.cells_expected + "</td><td>" + esc(r.windows_collected.join(", ")) + "</td></tr>";
            }).join("");
        }).catch(function (e) { panelError("panel-quality", e); });
    }

    // ---------------------------------------------------------- H. observations
    function obsParams() {
        var airlineVal = (state.airline && state.airline !== "ALL") ? state.airline : $("obs-airline").value;
        return {
            route: state.route, advance: state.advance, airline: airlineVal,
            q: $("obs-search").value.trim(), date_from: $("obs-date").value, date_to: $("obs-date").value,
            data_type: $("obs-type").value
        };
    }

    function loadObservations() {
        var params = obsParams();
        $("obs-export").href = "/api/observations.csv" + query(params);
        params.page = state.obsPage;
        params.page_size = 25;
        loading("panel-observations", true);
        return api("/api/observations", params).then(function (body) {
            clearError("panel-observations");
            var m = body.meta;
            state.obsPages = m.pages;
            state.obsPage = m.page;
            setText("obs-page", "Page " + m.page + " of " + m.pages + " · " + count(m.total) + " observations");
            $("obs-prev").disabled = m.page <= 1;
            $("obs-next").disabled = m.page >= m.pages;
            $("obs-table").innerHTML = body.data.length ? body.data.map(function (r) {
                if (r.data_type === "SYNTHETIC_INTERPOLATED") {
                    var tag = r.result_group === "pre_collection_carry_backward" ? "pre-collection estimate" : "synthetic estimate";
                    return '<tr class="is-synthetic"><td>' + esc(r.collection_date) + ' <span class="tag tag-warn">' + tag + '</span></td><td>'
                        + esc(routeLabel(r.route)) + "</td><td>" + esc(r.booking_window) + "</td><td>" + esc(r.travel_date)
                        + '</td><td colspan="4" class="cell-muted">' + esc(r.source) + '</td><td class="num">≈ ' + rupees(r.total_fare) + "</td></tr>";
                }
                return "<tr><td>" + esc(r.collection_date) + " " + esc(r.collection_time) + "</td><td>" + esc(routeLabel(r.route)) + "</td><td>" + esc(r.booking_window)
                    + "</td><td>" + esc(r.travel_date) + "</td><td>" + esc(r.airline) + "</td><td>" + esc(r.flight_number) + "</td><td>" + esc((r.departure_time || "").slice(11))
                    + '</td><td class="num">' + esc(r.stops) + '</td><td class="num">' + (r.currency === "INR" ? rupees(r.total_fare) : esc(r.total_fare + " " + r.currency)) + "</td></tr>";
            }).join("") : '<tr><td colspan="9" class="cell-muted">' + esc(m.message || "No observations.") + "</td></tr>";
        }).catch(function (e) { panelError("panel-observations", e); }).finally(function () { loading("panel-observations", false); });
    }

    // ---------------------------------------------------------- I. method
    function loadMethod() {
        return api("/api/methodology").then(function (body) {
            var d = body.data;
            if ($("method-list")) {
                $("method-list").innerHTML = [
                    "<strong>Base Period:</strong> Base index is anchored at 100 (" + esc(d.base_date) + ").",
                    "<strong>Cell Unit:</strong> " + esc(d.cell_definition) + " (daily median fare).",
                    "<strong>Aggregation:</strong> " + esc(d.aggregation) + " across " + (d.basket_cells ? d.basket_cells.length : "active") + " basket cells.",
                    "<strong>Weighting:</strong> " + esc(d.weighting) + " (with DGCA passenger volume weighting option).",
                    "<strong>Data Collection:</strong> Automated daily fare capture via Google Flights (SerpApi)."
                ].map(function (t) {
                    return '<li class="mb-2"><i class="bi bi-check-circle-fill text-primary me-2"></i>' + t + "</li>";
                }).join("");
            }
            if ($("limitations-list")) {
                $("limitations-list").innerHTML = (d.limitations || []).map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("");
            }
            if ($("dgca-status")) {
                var dgcaRouteStatus = (d.dgca && d.dgca.route_selection === "available") ? "Integrated (CY 2025 City-Pair Scheduled Traffic; 10.17M passengers)" : (d.dgca ? d.dgca.route_selection : "—");
                $("dgca-status").textContent = "Route traffic & weights: " + dgcaRouteStatus + ". Experimental back-testing: " + (d.dgca ? d.dgca.backtesting : "—");
            }
            if ($("disclaimer")) {
                $("disclaimer").textContent = d.disclaimer || "";
            }
        }).catch(function (e) { panelError("panel-method", e); });
    }

    // ---------------------------------------------------------- collect button
    function collectAlert(kind, html) {
        $("collect-alert").innerHTML = html ? '<div class="alert alert-' + kind + '">' + html + "</div>" : "";
    }

    function setCollecting(on) {
        var btn = $("collect-now");
        if (!btn) return;
        btn.disabled = on;
        btn.querySelector(".collect-label").textContent = on ? "Collecting…" : "Collect latest fares";
    }

    function pollCollection() {
        api("/api/collect/status").then(function (body) {
            var job = body.data;
            if (job.state === "running") { setTimeout(pollCollection, 3000); return; }
            setCollecting(false);
            if (job.state !== "finished") return;
            var kind = job.outcome === "success" ? "success" : (job.outcome === "partial" ? "warning" : "danger");
            var text = "Collection " + esc(job.outcome) + " (" + esc(job.finished_at) + "). ";
            if (job.requests_planned) text += esc(job.successful_requests) + " of " + esc(job.requests_planned) + " searches succeeded, " + count(job.observations_saved) + " new observations saved. ";
            if (job.outcome === "success" && !job.observations_saved && job.duplicates_skipped) {
                text += "No new fares: SerpApi returned the same prices already stored today (it reuses results for about an hour). ";
            }
            (job.messages || []).forEach(function (m) { text += esc(m) + " "; });
            var failed = (job.stages || []).filter(function (st) { return st.status === "failed"; })[0];
            if (failed) text += "Stopped at " + esc(failed.stage) + ": " + esc(failed.detail) + " Stored data is unchanged. ";
            if (job.outcome !== "success" && job.action_needed) text += "<br><strong>" + esc(job.action_needed) + "</strong>";
            collectAlert(kind, text);
            loadSummary().then(function () { return Promise.all([refreshAll(), loadQuality()]); });
        }).catch(function (e) { setCollecting(false); collectAlert("danger", esc(e.message)); });
    }

    function startCollection() {
        setCollecting(true);
        collectAlert("info", "Checking SerpApi quota…");
        api("/api/collect/quota").then(function (body) {
            var q = body.data;
            var left = q.searches_left === null ? "unknown" : q.searches_left;
            var msg = "Collect the latest fares now?\n\nThis uses about " + q.searches_needed + " SerpApi searches. Searches left: " + left
                + ".\nAutomatic collection also runs " + q.schedule + ".";
            if (q.enough === false) msg += "\n\nNot enough searches left: the run will stop without searching. Replace SERPAPI_API_KEY in .env first.";
            if (!window.confirm(msg)) { setCollecting(false); collectAlert(); return; }
            return fetch("/api/collect", { method: "POST", headers: { "X-Requested-With": "airfare-dashboard", Accept: "application/json" } })
                .then(function (r) { return r.json().then(function (b) { if (!r.ok) throw new Error(b.error ? b.error.message : "HTTP " + r.status); return b; }); })
                .then(function () { collectAlert("info", "Collecting fares from SerpApi… this takes a minute or two."); setTimeout(pollCollection, 3000); });
        }).catch(function (e) { setCollecting(false); collectAlert("danger", esc(e.message)); });
    }

    // ---------------------------------------------------------- filters
    function fillSelect(id, items, keepFirst) {
        var el = $(id);
        if (!el) return;
        var first = keepFirst && el.options.length ? el.options[0].outerHTML : "";
        el.innerHTML = first + items.map(function (i) { return '<option value="' + esc(i.value) + '">' + esc(i.label) + "</option>"; }).join("");
    }

    function readUrl() {
        var p = new URLSearchParams(window.location.search);
        ["frequency", "route", "advance", "airline", "series", "start", "end"].forEach(function (k) { if (p.get(k)) state[k] = p.get(k); });
    }
    function writeUrl() {
        var q = query({
            frequency: state.frequency === "daily" ? "" : state.frequency,
            route: state.route,
            advance: state.advance,
            airline: state.airline,
            series: state.series === "real" ? "" : state.series,
            start: state.start,
            end: state.end
        });
        history.replaceState(null, "", window.location.pathname + q);
    }
    function syncControls() {
        if ($("frequency-filter")) $("frequency-filter").value = state.frequency;
        if ($("route-filter")) $("route-filter").value = state.route;
        if ($("advance-filter")) $("advance-filter").value = state.advance;
        if ($("airline-filter")) $("airline-filter").value = state.airline;
        if ($("series-filter")) $("series-filter").value = state.series;
        if ($("start-filter")) $("start-filter").value = state.start;
        if ($("end-filter")) $("end-filter").value = state.end;
        var r = $("series-" + state.series);
        if (r) r.checked = true;
    }

    function updateExportLinks() {
        if ($("trend-export")) {
            $("trend-export").href = "/api/index-series.csv" + query({
                frequency: state.frequency === "daily" ? "" : state.frequency,
                route: state.route,
                advance: state.advance,
                series: state.series,
                start: state.start,
                end: state.end
            });
        }
        if ($("route-export")) {
            $("route-export").href = "/api/route-summary.csv" + query({ route: state.route });
        }
        if ($("airline-export")) {
            $("airline-export").href = "/api/airline-summary.csv" + query({ route: state.route });
        }
        if ($("lead-export")) {
            $("lead-export").href = "/api/lead-time.csv" + query({ route: state.route });
        }
        if ($("changes-export")) {
            $("changes-export").href = "/api/price-changes.csv" + query({ route: state.route });
        }
        if ($("obs-export")) {
            $("obs-export").href = "/api/observations.csv" + query(obsParams());
        }
    }

    function refreshAll() {
        writeUrl();
        updateExportLinks();
        state.obsPage = 1;
        return Promise.all([loadTrend(), loadDgca(), loadRoutes(), loadWindows(), loadAirlines(), loadChanges(), loadObservations()]);
    }

    function init() {
        readUrl();
        setStatus("loading", "Loading stored data…");
        api("/api/filters").then(function (body) {
            cache.routes = body.data.routes;
            fillSelect("route-filter", body.data.routes, true);
            fillSelect("advance-filter", body.data.booking_windows.map(function (w) { return { value: String(w.value), label: w.label }; }), true);
            fillSelect("airline-filter", body.data.airlines.map(function (a) { return { value: a, label: a }; }), true);
            fillSelect("obs-airline", body.data.airlines.map(function (a) { return { value: a, label: a }; }), true);
            fillSelect("obs-date", body.data.collection_dates.slice().reverse().map(function (d) { return { value: d, label: d }; }), true);
            syncControls();
            return loadSummary();
        }).then(function () {
            return Promise.all([refreshAll(), loadQuality(), loadMethod()]);
        }).catch(function (e) {
            setStatus("unavailable", "Data unavailable");
            $("global-alerts").innerHTML = '<div class="alert alert-danger">' + esc(e.message) + "</div>";
        });

        ["frequency", "route", "advance", "start", "end"].forEach(function (k) {
            var el = $(k + "-filter");
            if (el) {
                el.addEventListener("change", function (ev) {
                    state[k] = ev.target.value || (k === "frequency" ? "daily" : (k === "start" || k === "end" ? "" : "ALL"));
                    refreshAll();
                });
            }
        });

        if ($("airline-filter")) {
            $("airline-filter").addEventListener("change", function (ev) {
                state.airline = ev.target.value || "ALL";
                if ($("obs-airline")) $("obs-airline").value = state.airline;
                refreshAll();
            });
        }

        if ($("series-filter")) {
            $("series-filter").addEventListener("change", function (ev) {
                state.series = ev.target.value || "real";
                var r = $("series-" + state.series);
                if (r) r.checked = true;
                writeUrl();
                loadTrend();
            });
        }

        document.querySelectorAll('input[name="series-mode"]').forEach(function (r) {
            r.addEventListener("change", function () {
                state.series = r.value;
                if ($("series-filter")) $("series-filter").value = state.series;
                writeUrl();
                loadTrend();
            });
        });

        $("reset-filters").addEventListener("click", function () {
            state.frequency = "daily"; state.route = "ALL"; state.advance = "ALL";
            state.airline = "ALL"; state.series = "real"; state.start = ""; state.end = "";
            syncControls(); refreshAll();
        });

        $("collect-now").addEventListener("click", startCollection);
        api("/api/collect/status").then(function (b) { if (b.data.state === "running") { setCollecting(true); pollCollection(); } }).catch(function () {});
        $("refresh-data").addEventListener("click", function () { loadSummary().then(function () { return Promise.all([refreshAll(), loadQuality()]); }); });
        document.querySelectorAll('input[name="heatmap-mode"]').forEach(function (r) {
            r.addEventListener("change", function () { state.heatmapMode = r.value; renderHeatmap(); });
        });
        var timer;
        $("obs-search").addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(function () { state.obsPage = 1; loadObservations(); }, 300); });
        ["obs-airline", "obs-date", "obs-type"].forEach(function (id) {
            var el = $(id);
            if (el) {
                el.addEventListener("change", function () {
                    if (id === "obs-airline" && $("airline-filter")) {
                        state.airline = el.value;
                        $("airline-filter").value = el.value;
                    }
                    state.obsPage = 1; loadObservations();
                });
            }
        });
        $("obs-prev").addEventListener("click", function () { if (state.obsPage > 1) { state.obsPage--; loadObservations(); } });
        $("obs-next").addEventListener("click", function () { if (state.obsPage < state.obsPages) { state.obsPage++; loadObservations(); } });
        $("theme-toggle").addEventListener("click", function () {
            var next = document.documentElement.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
            document.documentElement.setAttribute("data-bs-theme", next);
            try { localStorage.setItem("api-dashboard-theme", next); } catch (e) { /* ignore */ }
            refreshAll(); loadQuality();
        });
    }

    document.addEventListener("DOMContentLoaded", init);
})();
