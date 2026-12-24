#!/usr/bin/env python3
"""Write the N9 browser's ad blocker (WebKit content rules): the ad and tracking networks found on most sites.

The browser's own choice, EasyList for WebKit (27,000 rules), takes the phone's CPU about two minutes to compile, after
every update of the list, and no page loads before that. This one takes about a second and never needs the network."""
import json, os
DOMAINS = """
doubleclick.net googlesyndication.com googleadservices.com google-analytics.com googletagservices.com adservice.google.com
googletagmanager.com 2mdn.net app-measurement.com
amazon-adsystem.com adnxs.com adnxs-simple.com adsrvr.org adform.net adformdsp.net advertising.com adtechus.com atdmt.com
criteo.com criteo.net taboola.com taboolasyndication.com outbrain.com outbrainimg.com revcontent.com mgid.com zergnet.com
rubiconproject.com pubmatic.com openx.net casalemedia.com indexww.com sharethrough.com smartadserver.com sovrn.com lijit.com
33across.com 3lift.com triplelift.com gumgum.com teads.tv yieldmo.com yieldlab.net media.net contextweb.com bidswitch.net
districtm.io emxdgt.com sonobi.com undertone.com conversantmedia.com spotxchange.com spotx.tv springserve.com freewheel.tv
fwmrm.net tremorhub.com unrulymedia.com vidazoo.com connatix.com primis.tech exco.net aniview.com seedtag.com kargo.com
ad.gt adgrx.com adkernel.com admanmedia.com admixer.net adroll.com adsafeprotected.com adsymptotic.com adtelligent.com
adthrive.com raptive.com mediavine.com ezoic.net ezodn.com ezojs.com nitropay.com playwire.com intergient.com publir.com
snigelweb.com freestar.com pub.network confiant-integrations.net clean.gg geoedge.be btloader.com blockthrough.com
improvedigital.com onetag-sys.com rtbhouse.com creativecdn.com smaato.net stackadapt.com synacor.com tapad.com turn.com
zemanta.com liadm.com liveintent.com id5-sync.com crwdcntrl.net bluekai.com krxd.net demdex.net everesttech.net omtrdc.net
2o7.net exelator.com eyeota.net agkn.com rlcdn.com mathtag.com mookie1.com serving-sys.com sitescout.com simpli.fi
w55c.net zeotap.com permutive.com permutive.app lotame.com quantserve.com quantcount.com scorecardresearch.com
imrworldwide.com moatads.com doubleverify.com adlightning.com flashtalking.com innovid.com celtra.com
chartbeat.com chartbeat.net parsely.com hotjar.com hotjar.io mouseflow.com fullstory.com crazyegg.com luckyorange.com
clarity.ms bat.bing.com ads.linkedin.com px.ads.linkedin.com ads-twitter.com analytics.twitter.com static.ads-twitter.com
analytics.tiktok.com ads.pinterest.com ct.pinterest.com tr.snapchat.com sc-static.net
ads.yahoo.com ads.reddit.com alb.reddit.com events.redditmedia.com mc.yandex.ru an.yandex.ru yandexadexchange.net
segment.com segment.io mixpanel.com amplitude.com heapanalytics.com kissmetrics.com newrelic.com nr-data.net
branch.io appsflyer.com adjust.com onesignal.com pushwoosh.com pushcrew.com webpushr.com izooto.com cleverpush.com
propellerads.com popads.net popcash.net adsterra.com exoclick.com exosrv.com juicyads.com trafficjunky.net clickadu.com
hilltopads.net bidvertiser.com infolinks.com vibrantmedia.com skimresources.com viglink.com sharethis.com addthis.com
histats.com statcounter.com cxense.com ml314.com bombora.com 6sc.co dianomi.com nativo.com postrelease.com
""".split()
# left out on purpose, sites break without them: Facebook's login script, Google's video ad kit, Optimizely, Piano
# cookie questions: the services most sites use (the browser's own list for this, "Hush", takes a minute to compile)
DOMAINS += """
cookielaw.org onetrust.com cookiebot.com cookiebot.eu consensu.org quantcast.mgr.consensu.org trustarc.com truste.com
usercentrics.eu didomi.io privacy-center.org sp-prod.net privacy-mgmt.com cookie-script.com cookiefirst.com iubenda.com
fundingchoicesmessages.google.com civiccomputing.com cookiepro.com osano.com termly.io cookieyes.com
""".split()
BANNERS = ["#onetrust-consent-sdk", "#onetrust-banner-sdk", "#CybotCookiebotDialog", "#CybotCookiebotDialogBodyUnderlay",
           "#qc-cmp2-container", ".qc-cmp2-container", "#truste-consent-track", ".truste_overlay", ".truste_box_overlay",
           "#usercentrics-root", "#usercentrics-cmp-ui", "#didomi-host", "[id^=\"sp_message_container\"]", "#iubenda-cs-banner",
           "#cookiescript_injected", ".fc-consent-root", ".cc-window.cc-banner", "#cookie-law-info-bar", ".cky-consent-container",
           ".osano-cm-window", "#cookie-notice", "#gdpr-cookie-message", ".cmplz-cookiebanner"]
HIDE = ["ins.adsbygoogle", ".adsbygoogle", "[id^=\"google_ads_iframe\"]", "[id^=\"div-gpt-ad\"]", "[id^=\"taboola-\"]",
        ".OUTBRAIN", ".trc_related_container", "amp-ad", "amp-embed[type=\"taboola\"]", "[class^=\"adthrive-ad\"]", ".mv-ad-box"]
rules = [{"trigger": {"url-filter": "^https?://([^/]*\\.)?" + d.replace(".", "\\.") + "[/:?]",
          "url-filter-is-case-sensitive": True, "load-type": ["third-party"]},
          "action": {"type": "block"}} for d in sorted(set(DOMAINS))]
rules.append({"trigger": {"url-filter": ".*"}, "action": {"type": "css-display-none", "selector": ", ".join(HIDE + BANNERS)}})
out = os.path.join(os.path.dirname(__file__), "../alpine-overlay/usr/share/n9/adblock.json")
with open(out, "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(r) for r in rules) + "\n]\n")
print(len(rules), "rules")
