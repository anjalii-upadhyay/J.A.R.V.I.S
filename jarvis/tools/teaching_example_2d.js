const LESSON = {
 view: '2d',
 title: 'How a web page reaches you',
 terms: [['request', 'Your browser asking a server for a page.'], ['packet', 'A small numbered piece of the data.'], ['router', 'Sends packets out on the right road.'], ['ISP', 'The company connecting you to the internet.'], ['server', 'The computer that has the website.'], ['response', 'The page coming back to you.']],
 quiz: [
  {q: 'Why is the request split into packets?', options: ['So it can travel in small pieces', 'To hide it from the router', 'Because the server asked for it'], answer: 0, right: 'Right. Small pieces travel, get rerouted and get resent easily.', wrong: 'Not quite. It is split so small pieces can travel and be resent on their own.'},
  {q: 'Packet 2 arrives before packet 1. What does the server do?', options: ['Throws both away', 'Puts them back in number order', 'Reads them in arrival order'], answer: 1, right: 'Exactly. The numbers let it rebuild the request in order.', wrong: 'Close. The numbers let the server put them back in order.'},
  {q: 'What does your home router do with your packets?', options: ['Stores the website', 'Sends them out towards your ISP', 'Writes the request'], answer: 1, right: 'Yes. Every packet leaving your house goes through it.', wrong: 'That is another part. The router sends your packets out towards your ISP.'},
 ],
 start: [0, 0, 1200],
 build(S) {
  const k = {};
  const A = 'M250,432 C290,432 300,432 335,432 C430,432 520,400 600,395 C650,392 690,410 730,425 C780,390 820,345 860,330 C930,305 1000,320 1060,335';
  const B = 'M250,432 C290,432 300,432 335,432 C430,432 520,400 600,395 C650,392 690,410 730,425 C780,470 830,515 870,520 C950,525 1010,420 1060,335';
  const R = 'M1060,335 C1050,470 960,540 760,545 C560,550 430,505 335,470 C300,458 270,458 250,458';
  const t = (x, y, s, w, size) => `<text x="${x}" y="${y}" text-anchor="middle" font-size="${size}"${w ? ' font-weight="600"' : ''}>${s}</text>`;
  // the whole scene, drawn three ways: a storybook (b), a clean diagram (i), a technical topology (p)
  S.art({
   b: `<rect width="1200" height="660" fill="url(#sky)"/>
    <path d="M0,300 C200,248 400,262 560,286 C720,250 900,254 1200,292 L1200,340 L0,340Z" fill="#9db8a6"/>
    <path d="M0,318 C300,298 700,300 1200,312 L1200,660 L0,660Z" fill="#acd88f"/>
    <g filter="url(#rough)">${[[920, 190, 60, 110], [985, 160, 40, 140], [1130, 170, 55, 130], [880, 235, 45, 65]].map(([x, y, w, h]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#8fa7c6" stroke="#4d5f7a" stroke-width="2"/>${[0, 1, 2, 3].map((r) => `<rect x="${x + 10}" y="${y + 12 + r * 24}" width="7" height="9" fill="#ffe27a"/>`).join('')}`).join('')}
    ${[A, B, R].map((d, i) => `<path d="${d}" fill="none" stroke="${i == 2 ? '#c09389' : '#7a7f88'}" stroke-width="${i == 2 ? 20 : 22}" stroke-linecap="round"/><path d="${d}" fill="none" stroke="#fff" stroke-width="2" stroke-dasharray="10 12"/>`).join('')}
    <rect x="70" y="290" width="180" height="180" fill="#f6dc9a" stroke="#6b5236" stroke-width="3"/><path d="M52,300 L160,206 L268,300Z" fill="#e2885b" stroke="#6b5236" stroke-width="3"/>
    <rect x="100" y="326" width="120" height="104" fill="#c4e4f1" stroke="#6b5236" stroke-width="3"/>
    <circle cx="140" cy="372" r="15" fill="#f3c39d" stroke="#6b5236" stroke-width="2"/><path d="M125,368 q15,-22 30,0" fill="#8a4b2a"/><circle cx="135" cy="374" r="1.8" fill="#333"/><circle cx="146" cy="374" r="1.8" fill="#333"/>
    <rect x="122" y="388" width="36" height="42" rx="8" fill="#f07b5c" stroke="#6b5236" stroke-width="2"/><rect x="100" y="420" width="120" height="10" fill="#c9965e" stroke="#6b5236" stroke-width="2"/>
    <path d="M162,418 L196,418 L206,394 L172,394Z" fill="#d6dbe2" stroke="#55606b" stroke-width="2"/>
    <rect x="333" y="352" width="5" height="70" fill="#6b5236"/><rect x="366" y="386" width="28" height="18" rx="9" fill="#5a6f8c" stroke="#333" stroke-width="2"/><rect x="378" y="404" width="4" height="18" fill="#6b5236"/>
    <rect x="518" y="336" width="46" height="50" fill="#e7a57d" stroke="#6b5236" stroke-width="3"/><path d="M512,338 L541,312 L570,338Z" fill="#b9573f" stroke="#6b5236" stroke-width="3"/>
    <rect x="572" y="262" width="80" height="126" fill="#c9694f" stroke="#6b5236" stroke-width="3"/>${[0, 1, 2, 3].map((r) => [0, 1, 2].map((c) => `<rect x="${582 + c * 22}" y="${274 + r * 26}" width="12" height="15" fill="#fbe3b0"/>`).join('')).join('')}
    <line x1="1040" y1="200" x2="1030" y2="172" stroke="#4d5f7a" stroke-width="3"/><line x1="1080" y1="200" x2="1090" y2="172" stroke="#4d5f7a" stroke-width="3"/><circle cx="1030" cy="170" r="6" fill="#ffe27a"/><circle cx="1090" cy="170" r="6" fill="#ffe27a"/>
    <rect x="1005" y="198" width="110" height="128" rx="14" fill="#a9c0dc" stroke="#4d5f7a" stroke-width="3"/><circle cx="1043" cy="236" r="4" fill="#333"/><circle cx="1077" cy="236" r="4" fill="#333"/><path d="M1046,252 q14,10 28,0" stroke="#333" stroke-width="3" fill="none"/><rect x="1048" y="296" width="24" height="30" fill="#7f97b6"/></g>
    <path class="march" d="M200,212 C400,60 800,60 1000,196" fill="none" stroke="#3f74c9" stroke-width="7" stroke-linecap="round" stroke-dasharray="18 12" marker-end="url(#arrow-blue)"/>
    <path class="march" d="M1100,500 C950,640 420,640 236,510" fill="none" stroke="#4f9a55" stroke-width="7" stroke-linecap="round" stroke-dasharray="18 12" marker-end="url(#arrow-green)"/>
    <g fill="#3b3b3b">${t(600, 88, 'Request', 0, 34)}${t(640, 648, 'Response', 0, 30)}${t(160, 512, 'Your Device', 0, 28)}${t(338, 330, 'Router', 0, 26)}${t(612, 240, 'ISP', 0, 30)}${t(925, 430, 'Internet', 0, 27)}${t(1060, 150, 'Website Server', 0, 26)}</g>`,
   i: `<rect width="1200" height="660" fill="#f3f7fb"/><rect width="1200" height="660" fill="url(#dots)"/>
    <path d="M700,300 C690,250 780,230 820,262 C850,215 960,222 980,280 C1040,285 1050,360 1010,380 C1060,430 1020,520 950,520 C920,580 800,575 780,530 C700,560 640,500 680,455 C630,430 650,330 700,300Z" fill="#e2ecf6" stroke="#c4d4e3" stroke-width="2"/>
    <path d="${A}" fill="none" stroke="#8aa3bb" stroke-width="3"/><path d="${B}" fill="none" stroke="#8aa3bb" stroke-width="3"/><path d="${R}" fill="none" stroke="#1f9d6b" stroke-width="3" stroke-dasharray="8 7"/>
    <path class="march" d="M200,212 C400,90 800,90 1000,196" fill="none" stroke="#2f6fe4" stroke-width="3" stroke-dasharray="18 12" marker-end="url(#arrow-blue)"/><path class="march" d="M1100,500 C950,630 420,630 236,510" fill="none" stroke="#1f9d6b" stroke-width="3" stroke-dasharray="18 12"/>
    <rect x="122" y="368" width="84" height="54" rx="4" fill="#fff" stroke="#16324a" stroke-width="3"/><rect x="108" y="422" width="112" height="9" rx="3" fill="#16324a"/>
    <rect x="306" y="398" width="60" height="24" rx="5" fill="#fff" stroke="#16324a" stroke-width="3"/><line x1="318" y1="398" x2="312" y2="378" stroke="#16324a" stroke-width="3"/><line x1="354" y1="398" x2="360" y2="378" stroke="#16324a" stroke-width="3"/>
    <rect x="580" y="318" width="64" height="64" rx="6" fill="#fff" stroke="#16324a" stroke-width="3"/>
    ${[[730, 425], [860, 330], [870, 520]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="13" fill="#fff" stroke="#16324a" stroke-width="3"/>`).join('')}
    <rect x="1025" y="215" width="72" height="112" rx="6" fill="#fff" stroke="#16324a" stroke-width="3"/>${[0, 1, 2, 3].map((r) => `<rect x="1035" y="${226 + r * 24}" width="52" height="14" rx="2" fill="#dbe6f0"/>`).join('')}
    <g fill="#16324a">${t(164, 460, 'Your laptop', 1, 15)}${t(164, 478, '192.168.1.10', 0, 13)}${t(336, 350, 'Home router', 1, 15)}${t(336, 368, 'public 203.0.113.7', 0, 13)}${t(612, 300, 'ISP', 1, 15)}${t(915, 440, 'Internet', 1, 17)}${t(1060, 180, 'Web server', 1, 15)}${t(1060, 198, '93.184.216.34', 0, 13)}</g>
    <g fill="#2f6fe4">${t(600, 100, 'Request (HTTP GET)', 1, 16)}</g><g fill="#1f9d6b">${t(640, 618, 'Response (HTTP 200)', 1, 16)}</g>`,
   p: `<rect width="1200" height="660" fill="#081017"/><rect width="1200" height="660" fill="url(#grid)"/>
    <path d="${A}" fill="none" stroke="#24506a" stroke-width="2"/><path d="${B}" fill="none" stroke="#24506a" stroke-width="2"/><path d="${R}" fill="none" stroke="#7a5a1e" stroke-width="2" stroke-dasharray="6 5"/>
    ${[[110, 436, 140, 44, 'client', '192.168.1.10'], [276, 386, 120, 40, 'home-gw', '203.0.113.7'], [552, 350, 120, 40, 'isp-edge', 'AS64500'], [695, 437, 70, 24, 'core-1', ''], [826, 304, 70, 24, 'core-2', ''], [836, 528, 70, 24, 'core-3', ''], [990, 282, 140, 50, 'web-1', '93.184.216.34:443']]
     .map(([x, y, w, h, a, b]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="4" fill="#0e1a24" stroke="#2f6d86" stroke-width="1.5"/><g fill="#7fe0ff">${t(x + w / 2, y + (b ? h / 2 - 3 : h / 2 + 4), a, 0, 12)}</g>${b ? `<g fill="#6f8fa3">${t(x + w / 2, y + h / 2 + 12, b, 0, 10.5)}</g>` : ''}`).join('')}
    <g fill="#4f7488">${[[470, 404, '3 ms'], [670, 398, '2 ms'], [790, 366, '9 ms'], [960, 306, '6 ms'], [800, 500, '7 ms'], [985, 470, '5 ms']].map(([x, y, s]) => t(x, y, s, 0, 10)).join('')}</g>
    <path class="march" d="M200,212 C400,90 800,90 1000,196" fill="none" stroke="#24506a" stroke-width="2" stroke-dasharray="18 12"/><g fill="#5f8aa0">${t(600, 110, 'client → web-1  tcp/443  TLS 1.3  GET /article', 0, 13)}</g><g fill="#a7843d">${t(640, 620, 'web-1 → client  HTTP/1.1 200 OK  14.2 kB', 0, 13)}</g>`,
  });
  k.rA = S.path(A); k.rB = S.path(B); k.rR = S.path(R);
  k.fIsp = S.frac(k.rA, [600, 395]); k.fJ1 = S.frac(k.rA, [730, 425]); k.fJ1B = S.frac(k.rB, [730, 425]);
  // the router's signpost (beginner) turns around its post, so it is drawn around its own origin
  k.arm = S.art({b: `<g filter="url(#rough)"><rect x="-21" y="-15" width="42" height="30" rx="4" fill="#4f9a55" stroke="#2f5e33" stroke-width="2"/><path d="M0,9 L0,-7 M-6,-1 L0,-8 L6,-1" stroke="#fff" stroke-width="3" fill="none"/></g>`, i: '', p: ''}, [335, 359]);
  // the request as one letter, before it is split
  k.letter = S.art({
   b: `<g filter="url(#rough)"><rect x="-80" y="-38" width="160" height="76" rx="4" fill="#fffaf0" stroke="#6b5236" stroke-width="2.5"/></g><text text-anchor="middle" fill="#3b3b3b"><tspan x="0" y="-10" font-size="17">Dear server,</tspan><tspan x="0" y="12" font-size="17">can I see this page?</tspan></text>`,
   i: `<rect x="-86" y="-34" width="172" height="68" rx="8" fill="#fff" stroke="#2f6fe4" stroke-width="2"/><text font-size="13" fill="#16324a"><tspan x="-74" y="-12" font-weight="600" fill="#2f6fe4">HTTP request</tspan><tspan x="-74" y="6">GET /article</tspan><tspan x="-74" y="23">Host: myblog.example</tspan></text>`,
   p: `<rect x="-96" y="-34" width="192" height="68" rx="4" fill="#06121a" stroke="#5fd4f4" stroke-width="1.3"/><text font-size="11" fill="#9fe8ff"><tspan x="-86" y="-14">GET /article HTTP/1.1</tspan><tspan x="-86" y="2">Host: myblog.example</tspan><tspan x="-86" y="18" fill="#ffb547">→ TLS → TCP → 4 segs</tspan></text>`,
  }, [340, 285], {o: 0, s: .4});
  k.pk = [1, 2, 3, 4].map((n) => S.packet({n, of: 4, text: {p: `seq${n}`}}, [340, 285], {o: 0}));
  k.res = [1, 2, 3].map((n) => S.packet({n, of: 3, kind: 'res', text: {p: `200|${n}/3`}}, [1060, 335], {o: 0}));
  k.page = S.art({b: '<path d="M164,416 L194,416 L203,396 L173,396Z" fill="#fff"/><path d="M176,401 L196,401 M174,406 L192,406" stroke="#f07b5c" stroke-width="2"/>', i: '<rect x="130" y="376" width="68" height="8" fill="#2f6fe4"/><rect x="130" y="392" width="52" height="5" fill="#9fb7cc"/><rect x="130" y="404" width="60" height="5" fill="#9fb7cc"/>', p: '<text x="180" y="505" text-anchor="middle" font-size="11" fill="#3fe0a0">200 OK · rendered</text>'}, [0, 0], {o: 0});
  k.block = S.art({b: '<rect x="-26" y="-12" width="52" height="16" fill="#fff" stroke="#c0392b" stroke-width="2"/><path d="M-20,-12 l10,16 M0,-12 l10,16" stroke="#e74c3c" stroke-width="5"/>', i: '<path d="M-10,-10 L10,10 M10,-10 L-10,10" stroke="#e0473c" stroke-width="4"/>', p: '<path d="M-10,-10 L10,10 M10,-10 L-10,10" stroke="#ff4d5e" stroke-width="3"/><text y="-16" text-anchor="middle" font-size="11" fill="#ff4d5e">DOWN</text>'}, S.at(k.rA, .8), {o: 0});
  k.boom = S.art('<circle r="22" fill="none" stroke="#d9473c" stroke-width="3"/><path d="M-8,-8 L8,8 M8,-8 L-8,8" stroke="#d9473c" stroke-width="4"/>', S.at(k.rA, .78), {o: 0});
  k.resend = S.packet({n: 3, of: 4, text: {p: 'seq3|resent'}}, [250, 432], {o: 0});
  k.trafA = S.flow(k.rA, {count: 4, speed: .1}); k.trafB = S.flow(k.rB, {count: 4, speed: .14});
  k.cars = S.level === 'b' ? [['#5b8bd6', k.rB], ['#e2885b', k.rR]].map(([c]) => S.art(`<rect x="-11" y="-6" width="22" height="11" rx="4" fill="${c}" stroke="#333" stroke-width="1.5"/><rect x="-4" y="-10" width="10" height="6" rx="2" fill="#cfe8f3" stroke="#333" stroke-width="1.2"/>`)) : [];
  return k;
 },
 tick(S, k, t) {
  k.cars.forEach((c, i) => { const p = i ? k.rR : k.rB, u = (t * (i ? .05 : .07) + i * .5) % 1, [x, y] = S.at(p, u), [x2, y2] = S.at(p, Math.min(1, u + .01)); S.place(c, [x, y - 4], Math.atan2(y2 - y, x2 - x) * 57.3); });
 },
 beats: [
  {b: 'You click a link. Your laptop writes a request, like a letter asking the website: can I see this page, please?', i: 'You click a link, and your browser builds an HTTP request: GET /article, for the server at myblog.example.', p: 'The browser resolves myblog.example, opens TCP and TLS to port 443, and prepares GET /article.', term: 'request',
   run: (S, k) => { S.zoom([20, 230, 440]); S.fade(k.letter, 1, .6, .8); S.grow(k.letter, 1, .6, .8); }},
  {b: 'The letter is too big for one envelope, so it is split into small numbered envelopes called packets.', i: 'The request is split into packets, each carrying the source address, the destination address and a number.', p: 'TCP cuts the stream into segments and IP wraps each one: source 192.168.1.10, destination 93.184.216.34.', term: 'packet',
   run: (S, k) => { S.fade(k.letter, 0, .4, .6); k.pk.forEach((p, i) => { S.fade(p, 1, .3, .9 + i * .25); S.move(p, [283 + i * 38, 300], .6, .9 + i * .25); }); }},
  {b: 'Your router is the post box at your gate: every envelope leaving the house goes through it, and it points them the right way.', i: 'Your home router forwards the packets to your ISP, swapping your private address for your public one. That is NAT.', p: 'home-gw matches the default route to the ISP and rewrites the source to 203.0.113.7:61012.', term: 'router',
   run: (S, k) => { S.zoom([170, 250, 480]); S.turn(k.arm, 70, .8, .4); S.say({b: 'Out you go:\ntake the ISP road!', i: 'NAT: 192.168.1.10\n→ 203.0.113.7', p: 'SNAT :52344 → 203.0.113.7:61012\n0.0.0.0/0 → isp gateway'}, [450, 350]);
    k.pk.forEach((p, i) => { S.move(p, S.at(k.rA, 0), .4, .3 + i * .8); S.along(p, k.rA, 4, .7 + i * .8, {from: 0, to: k.fIsp}); }); }},
  {b: 'The ISP is the big post office for your area. It connects your street to all the other roads in the world.', i: 'Your ISP is your way onto the internet. Its routers look at the destination and choose the next network.', p: 'isp-edge looks up 93.184.216.0/24 in its BGP table and forwards towards AS64510.', term: 'ISP',
   run: (S, k) => { S.zoom([440, 200, 420]); S.say({b: 'Off you go,\ninto the internet!', i: 'Next hop: towards\n93.184.216.34', p: 'lookup 93.184.216.0/24\n→ AS64510 via core-1'}, [612, 250]); k.pk.forEach((p, i) => S.along(p, k.rA, 1.6, .8 + i * .5, {to: k.fJ1})); }},
  {b: 'On the internet, envelopes can take different roads. If one road is busy, routers simply send them another way.', i: 'Every router picks the best next hop on its own, so packets of one request can take different paths.', p: 'Each hop forwards independently, so segments can take different paths and arrive out of order.', term: 'internet',
   run: (S, k) => { S.zoom([640, 240, 520]); k.pk.forEach((p, i) => i % 2 ? S.along(p, k.rB, 2.6, .5 + i * .5, {from: k.fJ1B, to: 1}) : S.along(p, k.rA, 4.6, .5 + i * .5, {to: 1}));
    S.label({b: 'a shortcut!', i: 'faster path', p: 'core-3: 12 ms'}, [870, 500], {cls: 'green'}); }},
  {b: 'At the website server, the envelopes are put back in number order, and the letter can finally be read.', i: 'The server reassembles the packets in order using their numbers, then the web server reads the request.', p: 'web-1 reorders the segments by sequence number, acknowledges them, and passes the request to nginx.', term: 'server',
   run: (S, k) => { S.zoom([780, 160, 420]); [1, 3, 0, 2].forEach((j, slot) => S.move(k.pk[j], [978 + slot * 52, 356], .6, .2 + slot * .2)); k.pk.forEach((p, i) => S.move(p, [978 + i * 52, 356], .9, 3));
    S.say({b: '1, 2, 3, 4.\nNow I can read it!', i: 'Reassembled:\npackets 1 to 4', p: 'reassembly 1..4 OK\n→ nginx → php-fpm'}, [890, 275]); }},
  {b: 'The server writes back with the web page, in envelopes too, and they travel all the way home to your laptop.', i: 'The response, HTTP 200 with the page, comes back as packets, and the router swaps the address back.', p: 'HTTP/1.1 200 OK returns in three segments; home-gw maps 61012 back to 192.168.1.10.', term: 'response',
   run: (S, k) => { S.zoom([0, 0, 1200]); k.pk.forEach((p) => S.fade(p, 0, .5)); k.res.forEach((r, i) => { S.fade(r, 1, .3, .4 + i * .6); S.along(r, k.rR, 4.5, .4 + i * .6, {from: 0, to: 1}); S.fade(r, 0, .3, 4.9 + i * .6); }); S.fade(k.page, 1, .5, 6.3); }},
  {b: 'Request out, packets travel, response back. All of that happens in less than a second.', i: 'Request, router, ISP, internet, server and response: usually a few hundred milliseconds end to end.', p: 'One round trip here is about 40 ms; the handshakes add round trips, which is why keep-alive and CDNs matter.',
   // the summary is a flowchart with moving dots, not the whole animation again
   run: (S, k) => { const veil = S.art({b: '<rect width="1200" height="660" fill="#fffaf0" opacity=".88"/>', i: '<rect width="1200" height="660" fill="#f3f7fb" opacity=".92"/>', p: '<rect width="1200" height="660" fill="#081017" opacity=".9"/>'}, [0, 0], {o: 0}); S.fade(veil, 1, .6);
    const c = S.chart([{id: 'a', text: {b: 'Your laptop', i: 'Laptop', p: 'client'}, at: [140, 330]}, {id: 'r', text: {b: 'Router', i: 'Router (NAT)', p: 'home-gw'}, at: [365, 330]}, {id: 's', text: {b: 'ISP', p: 'isp-edge'}, at: [585, 330]},
     {id: 'n', text: {b: 'Internet', p: 'core-1..3'}, at: [800, 330]}, {id: 'w', text: {b: 'Server', i: 'Web server', p: 'web-1'}, at: [1040, 330]}], [['a', 'r', {b: 'letter', i: 'request', p: 'GET'}], ['r', 's'], ['s', 'n'], ['n', 'w', {b: 'packets', i: 'packets', p: 'segments'}]]);
    c.dots.on = true; S.label({b: 'and back again, in less than a second!', i: 'Response returns the same way: ≈ 300 ms', p: 'RTT ≈ 40 ms; response via DNAT'}, [600, 450], {cls: 'amber'}); }},
 ],
 bench: {
  road: {label: 'Close a road', run: (S, k, on) => { S.fade(k.block, on ? 1 : 0, .4); k.trafA.on = !on; k.trafB.on = on; return on ? S.pick({b: 'The upper road is closed, so the routers send every envelope down the lower road.', i: 'A link is down: the routers send every packet over the other path.', p: 'core-2 link down: routing reconverges and all traffic goes via core-3.'}) : 'Road open again.'; }},
  lose: {label: 'Lose a packet', run: (S, k, on) => { S.fade(k.boom, on ? 1 : 0, .4); if (on) { S.fade(k.resend, 1, .2, 1); S.along(k.resend, k.rA, 3.5, 1, {from: 0, to: 1}); } else S.fade(k.resend, 0, .3);
   return on ? S.pick({b: 'Envelope 3 got lost! The server never got it, so your laptop sends it again.', i: 'Packet 3 was dropped. No acknowledgement came back, so your laptop resends it.', p: 'seq 3 dropped at core-2: three duplicate ACKs trigger a fast retransmit.'}) : 'Back to normal.'; }},
 },
};
