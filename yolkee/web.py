"""Web app back end. Listens only on 127.0.0.1; Tailscale Serve adds HTTPS and exposes it only to your private network.

Sign-in has three layers:
1. Network: only devices in your Tailscale network can connect (never use Funnel, which would make it public).
2. Optional: the Tailscale-User-Login header added by Tailscale Serve must match your account.
3. App: a one-time code (from start.command, the Setup page, Telegram /web, or `python -m yolkee.pair`) is
   exchanged for a 90-day session cookie (HttpOnly, SameSite=Strict). Every change also requires an X-Yolkee
   header, which blocks cross-site request forgery.
"""
from __future__ import annotations

from .api.common import (  # shared with every part of the web app (yolkee/api/common.py)
    os,
    Actions, COOKIE, Core, LOCK_IDLE, LOCK_OK, PUBLIC, SESSION_MAX_AGE, STATIC,
    _log_path, asyncio, device_name, json, log, macicons, re, secrets,
    setup_check, switches, time, web,
)
from .api.prefs import PrefsRoutes
from .api.tasks import TaskRoutes
from .api.setup import SetupRoutes
from .api.live import LiveRoutes
from .api.dev import DevRoutes
from .api.me import MeRoutes
from .api.voice import VoiceRoutes
from .api.ai import AiRoutes
from .api.devices import DeviceRoutes
from .api.accounts import AccountRoutes
from .api.calendar import CalendarRoutes
from .api.health import HealthRoutes
from .api.shopping import ShoppingRoutes
from .api.money import MoneyRoutes
from .api.news import NewsRoutes
from .api.friends import FriendRoutes
from .api.browser import BrowserRoutes
from .api.tabs import TabRoutes
from .api.apps import AppRoutes
from .api.agui import AguiRoutes


class WebFrontend(PrefsRoutes, TaskRoutes, SetupRoutes, LiveRoutes, DevRoutes, MeRoutes, VoiceRoutes, AiRoutes, DeviceRoutes, AccountRoutes, CalendarRoutes, HealthRoutes, ShoppingRoutes, MoneyRoutes, NewsRoutes, FriendRoutes, BrowserRoutes, TabRoutes, AppRoutes, AguiRoutes):
    def __init__(self, core: Core):
        self.core = core
        self.cfg = core.cfg
        self.clients: set[asyncio.Queue] = set()
        self.failed_logins: list[tuple[float, str]] = []   # (when, which device)
        self.challenges: dict[str, tuple[str, float]] = {}
        from .browser import Browser
        self.browser = Browser(core.db)
        self.browser.waiting = self._task_waiting
        from .chrome import ChromeLink
        self.chrome = ChromeLink(self.browser)   # your own Chrome, through the Yolkee extension (see chrome.py)
        self.chrome.thread_of = lambda task: ((self.core.db.get_task(task) or {"thread_id": 0})["thread_id"] or 0)
        from . import secret as _secret
        self.internal = _secret.INTERNAL      # only Yolkee's own helpers know it; never in children's environment
        self._mac_name = ""
        self.site_runner: web.AppRunner | None = None
        self.actions = Actions(self.cfg)
        core.listeners.append(self.on_core_event)
        try:
            from .push import Push
            self.push = Push(self.cfg.work_root)
        except Exception as e:      # cryptography missing: notifications just aren't offered
            log.warning("notifications unavailable: %s", e)
            self.push = None
        self.app = self.build_app()

    def build_app(self) -> web.Application:
        app = web.Application(middlewares=[self.security_mw], client_max_size=25 * 1024 * 1024)
        r = app.router
        for path in ("/", "/login", "/setup"):
            r.add_get(path, self.index)
        r.add_get("/manifest.webmanifest", self.manifest)
        r.add_get("/sw.js", self.static_file("sw.js", "application/javascript"))
        for name in ("icon-192.png", "icon-512.png", "apple-touch-icon.png", "mac-icon.png"):   # mac-icon: the Dock
            r.add_get(f"/{name}", self.icon_file(name))
        r.add_get("/api/ping", self.ping)
        r.add_get("/api/device/prefs", self.device_prefs)
        r.add_delete("/api/watches/{wid}", self.watch_stop)
        r.add_get("/api/jobs", self.jobs_view)
        r.add_post("/api/presence", self.presence)
        r.add_get("/api/tabdots", self.tab_dots)
        r.add_post("/api/tabdots", self.tab_dots)
        r.add_post("/api/jobs", self.jobs_add)
        r.add_post("/api/jobs/{jid}", self.jobs_op)
        r.add_delete("/api/jobs/{jid}", self.jobs_op)
        r.add_get("/api/usuals", self.usuals_view)
        r.add_delete("/api/usuals/{uid}", self.usual_remove)
        r.add_post("/api/usuals/{uid}/order", self.usual_order)
        r.add_post("/api/agui", self.agui_run)                # any AG-UI client (api/agui.py)
        r.add_get("/api/skills", self.skills_view)
        r.add_post("/api/skills", self.skills_view)
        r.add_get("/api/plugins", self.plugins_view)
        r.add_post("/api/plugins", self.plugins_add)
        r.add_post("/api/plugins/{pid}", self.plugins_edit)
        r.add_get("/api/activity", self.activity_view)
        r.add_post("/api/activity/undo", self.activity_undo)
        r.add_post("/api/activity/trust", self.activity_trust)
        r.add_post("/api/device/prefs", self.device_prefs)
        r.add_get("/api/dev", self.dev_view)
        r.add_get("/api/whatsnew", self.whats_new)
        r.add_post("/api/dev", self.dev_set)
        r.add_post("/api/dev/tasks", self.dev_task)
        r.add_post("/api/dev/update", self.dev_update)
        r.add_post("/api/dev/undo", self.dev_undo)
        r.add_delete("/api/dev/{cid:\\d+}", self.dev_delete)
        r.add_post("/api/dev/clear", self.dev_clear)
        r.add_post("/api/login", self.login)
        r.add_post("/api/logout", self.logout)
        r.add_get("/api/health", self.health)
        r.add_get("/api/tasks", self.list_tasks)
        r.add_post("/api/tasks", self.create_task)
        r.add_get("/api/tasks/{tid:\\d+}", self.get_task)
        r.add_post("/api/tasks/{tid:\\d+}/stop", self.stop_task)
        r.add_post("/api/tasks/{tid:\\d+}/retry", self.retry_task)
        r.add_post("/api/tasks/{tid:\\d+}/continue", self.continue_task)
        r.add_post("/api/approvals/{aid:\\d+}/{action:approve|reject|revise|edit|handoff|always|pick|applepay}", self.approval_action)
        r.add_get("/api/files/{tid:\\d+}/{name:.+}", self.get_file)
        r.add_get("/api/stream", self.stream)
        r.add_get("/api/setup", self.setup)
        r.add_post("/api/setup/test-ai", self.setup_test_ai)
        r.add_post("/api/setup/test-mail", self.setup_test_mail)
        r.add_get("/api/setup/qr", self.setup_qr)
        r.add_post("/api/settings", self.settings)
        r.add_post("/api/setup/action", self.setup_action)
        r.add_post("/api/switch", self.flip)
        r.add_get("/api/devices", self.devices)
        r.add_get("/api/macs", self.macs_view)
        r.add_get("/api/tailscale/lock", self.tailscale_lock_view)
        r.add_post("/api/tailscale/lock", self.tailscale_lock_set)
        r.add_post("/api/macs/window", self.macs_window)
        r.add_post("/api/macs/own", self.macs_own)
        r.add_get("/api/perms", self.perms_status)
        r.add_get("/api/accounts", self.accounts_view)
        r.add_post("/api/sites/signin", self.sites_signin)
        r.add_post("/api/sites/code", self.sites_code)
        r.add_post("/api/sites/open", self.sites_open)
        r.add_post("/api/sites/done", self.sites_done)
        r.add_post("/api/sites/{lid}/refresh", self.sites_refresh)
        r.add_get("/api/calendar", self.calendar_view)
        r.add_get("/api/calendar/calendars", self.calendar_list)
        r.add_post("/api/calendar/main", self.calendar_main)
        r.add_post("/api/calendar/tidy", self.calendar_tidy)
        r.add_get("/api/calendar/done", self.calendar_done)
        r.add_post("/api/calendar/undo", self.calendar_undo)
        r.add_post("/hook/health/{token}", self.health_push)
        r.add_get("/hook/health-shortcut/{once}", self.health_shortcut_file)
        r.add_get("/hook/health-setup/{once}", self.health_setup_page)
        r.add_post("/api/health/shortcut/mac", self.health_shortcut_on_mac)
        r.add_post("/api/health/ask-phone", self.health_ask_phone)
        r.add_post("/api/health/shortcut", self.health_shortcut_link)
        r.add_get("/api/health/overview", self.health_view)
        r.add_get("/api/health/metric/{key}", self.health_metric)
        r.add_get("/api/health/me", self.health_me)
        r.add_post("/api/health/me", self.health_me_save)
        r.add_post("/api/health/medications", self.health_meds)
        r.add_post("/api/health/dated", self.health_dated)
        r.add_get("/api/health/mental", self.health_mental)
        r.add_post("/api/health/mental", self.health_mental_save)
        r.add_post("/api/health/mental/remove", self.health_mental_remove)
        r.add_get("/api/health/meals", self.meals_view)
        r.add_post("/api/health/meals", self.meals_add)
        r.add_delete("/api/health/meals/{mid}", self.meals_remove)
        r.add_post("/api/health/meals/{mid}/edit", self.meals_edit)
        r.add_get("/api/health/calories", self.calories_view)
        r.add_post("/api/health/calories/goal", self.calories_goal)
        r.add_get("/api/health/meals/{mid}/photo", self.meals_photo)
        r.add_post("/api/meals/photos", self.meals_photos_setting)
        r.add_post("/api/health/meals/plan", self.meals_plan)
        r.add_get("/api/shopping", self.shop_view)
        r.add_post("/api/shopping/search", self.shop_search)
        r.add_delete("/api/shopping/search/{sid}", self.shop_search_remove)
        r.add_post("/api/shopping/buy", self.shop_buy)
        r.add_post("/api/shopping/live", self.shop_live)
        r.add_post("/api/shopping/compare", self.shop_compare)
        r.add_post("/api/shopping/start", self.shop_start)
        r.add_get("/api/stores", self.stores_list)
        r.add_post("/api/stores", self.stores_add)
        r.add_delete("/api/stores/{sid}", self.stores_remove)
        r.add_get("/api/shopping/stores", self.shop_stores)
        r.add_post("/api/shopping/stores", self.shop_stores_save)
        r.add_post("/api/shopping/track", self.shop_track)
        r.add_post("/api/shopping/profile", self.shop_profile)
        r.add_delete("/api/shopping/order/{oid}", self.shop_order_remove)
        r.add_post("/api/shopping/order/{oid}/got", self.shop_order_got)
        r.add_post("/api/health/apple-export", self.health_apple_export)
        r.add_get("/api/health/apple-export/status", self.health_apple_export_status)
        r.add_get("/api/health/records", self.hr_list)
        r.add_get("/api/search", self.search_all)
        r.add_post("/api/health/records", self.hr_add)
        r.add_delete("/api/health/records/{rid}", self.hr_remove)
        r.add_get("/api/health/records/{rid}/file", self.hr_file)
        r.add_post("/api/health/allow", self.hr_allow)
        r.add_post("/api/health/sync", self.hr_sync)
        r.add_post("/api/health/finder", self.hr_finder)
        r.add_get("/api/health/results", self.hr_results)
        r.add_post("/api/health/records/tidy", self.hr_tidy)
        r.add_get("/api/health/wearables", self.wear_list)
        r.add_post("/api/health/wearables/{pid}/{op}", self.wear_op)
        r.add_post("/api/health/portals", self.hr_portal_add)
        r.add_get("/api/insurance", self.ins_view)
        r.add_delete("/api/insurance/{kind}/{iid}", self.ins_remove)
        r.add_delete("/api/health/portals/{site}", self.hr_portal_remove)
        r.add_get("/api/health/setup", self.health_setup)
        r.add_post("/api/health/new-link", self.health_new_link)
        r.add_get("/api/money", self.money_view)
        r.add_post("/api/money/keys", self.money_keys)
        r.add_post("/api/money/link", self.money_link)
        r.add_post("/api/money/connect", self.money_connect)
        r.add_post("/api/money/sync", self.money_sync)
        r.add_delete("/api/money/banks/{item}", self.money_remove)
        r.add_get("/api/money/month", self.money_month)
        r.add_post("/api/money/flags/{tx}", self.money_flag)
        r.add_get("/api/money/tx", self.money_tx)
        r.add_post("/api/money/tx/{tx}", self.money_mark)
        r.add_get("/api/money/subscriptions", self.money_subs)
        r.add_post("/api/money/budget", self.money_budget)
        r.add_get("/api/money/new", self.money_new)
        r.add_post("/api/money/new/{tx}/done", self.money_new_done)
        r.add_get("/api/feed", self.feed_view)
        r.add_get("/api/tabs", self.tabs_get)
        r.add_get("/api/shortcuts", self.shortcuts_get)
        r.add_post("/api/shortcuts", self.shortcuts_set)
        r.add_post("/api/tabs", self.tabs_set)
        r.add_get("/api/news", self.news_view)
        r.add_post("/api/news/sources", self.news_sources)
        r.add_post("/api/feed/event", self.feed_event)
        r.add_get("/api/feed/read", self.feed_read)
        r.add_post("/api/feed/key", self.feed_key)
        r.add_post("/api/feed/translate", self.feed_translate)
        r.add_get("/api/mail/{mid}", self.mail_open)
        r.add_get("/api/mail/{mid}/link", self.mail_link)
        r.add_get("/api/messages/thread", self.messages_thread)
        r.add_get("/api/home", self.home_view)
        r.add_get("/api/suggest", self.suggest_view)
        r.add_post("/api/suggest/hide", self.suggest_hide)
        r.add_get("/api/context", self.context_view)
        r.add_delete("/api/context", self.context_off)
        r.add_get("/api/weather", self.weather_view)
        r.add_post("/api/sites/arm", self.sites_arm)
        r.add_get("/api/snapshot", self.snapshot_view)
        r.add_get("/api/friends", self.friends_view)
        r.add_get("/api/usage", self.usage_view)
        r.add_post("/api/friends/connect", self.friends_connect)
        r.add_post("/api/friends/plan", self.friends_plan)
        r.add_post("/api/friends/together", self.friends_together)
        r.add_post("/api/friends/perm", self.friends_perm)
        r.add_post("/api/friends/remove", self.friends_remove)
        r.add_post("/api/friends/post", self.friends_post)
        r.add_post("/api/friends/post/{pid}/{act}", self.friends_post_act)
        r.add_post("/api/friends/interests", self.friends_interests)
        r.add_post("/api/friends/mute", self.friends_mute)
        r.add_get("/api/meetings/now", self.meeting_now)
        r.add_post("/api/meetings/start", self.meeting_start)
        r.add_post("/api/meetings/{mid}/chunk", self.meeting_chunk)
        r.add_get("/api/meetings/{mid}", self.meeting_view)
        r.add_post("/api/meetings/{mid}/stop", self.meeting_stop)
        r.add_post("/api/meetings/{mid}/jots", self.meeting_jots)
        r.add_post("/api/meetings/{mid}/mark", self.meeting_mark)
        r.add_get("/api/briefing", self.briefing_view)
        r.add_get("/api/podcast", self.podcast_view)
        r.add_post("/api/podcast", self.podcast_set)
        r.add_get("/api/podcast/audio", self.podcast_audio)
        r.add_get("/api/briefing/suggest", self.briefing_suggest)
        r.add_post("/api/briefing/times", self.briefing_times)
        r.add_get("/api/briefing/archive", self.briefing_archive)
        r.add_post("/api/briefing/topics", self.briefing_topics)
        r.add_post("/api/briefing/refresh", self.briefing_refresh)
        r.add_post("/api/briefing/open", self.briefing_open)
        r.add_get("/api/identity/knowledge", self.identity_knowledge)
        r.add_get("/api/style", self.style_view)
        r.add_post("/api/style", self.style_save)
        r.add_post("/api/style/refresh", self.style_refresh)
        r.add_post("/api/identity/export", self.identity_export)
        r.add_post("/hook/ask/{token}", self.siri_ask)
        r.add_get("/hook/ask-shortcut/{once}", self.siri_shortcut_file)
        r.add_get("/api/siri", self.siri_view)
        r.add_post("/api/siri/shortcut", self.siri_shortcut_link)
        r.add_post("/api/siri/shortcut/mac", self.siri_shortcut_on_mac)
        r.add_post("/api/siri/new-link", self.siri_new_link)
        r.add_post("/api/siri/always", self.siri_always)
        r.add_get("/api/file/{tok}", self.file_get)
        r.add_post("/api/packages/{pid}/remind", self.package_remind)
        r.add_post("/api/packages/{pid}/pin", self.package_pin)
        r.add_post("/api/packages/{pid}/picked", self.package_picked)
        r.add_post("/api/packages/{pid}/got", self.package_got)
        r.add_get("/api/daily", self.daily_view)
        r.add_post("/api/daily", self.daily_save)
        r.add_post("/api/home/{iid}/done", self.home_done)
        r.add_get("/api/mail-important", self.mail_important)
        r.add_get("/api/booking", self.booking_info)
        r.add_post("/api/booking/link", self.booking_link)
        r.add_get("/api/booking/groups", self.booking_groups)
        r.add_get("/api/drive", self.drive_view)
        r.add_post("/api/booking/groups/{k}/book", self.booking_group_book)
        r.add_post("/api/mail-important/{mid}/done", self.mail_important_done)
        r.add_post("/api/mail-important/{mid}/pin", self.mail_important_pin)
        r.add_post("/api/mail-important/{mid}/always", self.mail_important_always)
        r.add_get("/api/mail-log", self.mail_log)
        r.add_post("/api/home/{iid}/pin", self.home_pin)
        r.add_post("/api/refresh", self.home_refresh)
        r.add_post("/api/client-log", self.client_log)
        r.add_get("/api/notebook", self.notebook_list)
        r.add_get("/api/notebook/{iid}", self.notebook_get)
        r.add_delete("/api/notebook/{iid}", self.notebook_delete)
        r.add_get("/api/notebook/{iid}/audio/{name}", self.notebook_audio)
        r.add_post("/api/notebook/{iid}/action", self.notebook_action)
        r.add_get("/api/reports", self.reports_list)
        r.add_get("/api/reports/{rid}", self.report_get)
        r.add_post("/api/reports/now", self.report_now)
        r.add_get("/api/refresh", self.home_refresh_view)
        r.add_post("/api/calendar", self.calendar_add)
        r.add_post("/api/calendar/change", self.calendar_change)
        r.add_post("/api/accounts/google", self.accounts_google)
        r.add_get("/api/about", self.about_view)
        r.add_post("/api/about/refresh", self.about_refresh)
        r.add_get("/api/learned", self.learned_view)
        r.add_post("/api/learned/refresh", self.learned_refresh)
        r.add_post("/api/learned/forget", self.learned_forget)
        r.add_get("/api/update", self.update_check)
        r.add_post("/api/speak", self.speak)
        r.add_get("/api/ics", self.ics)
        r.add_post("/internal/browser", self.browser_internal)
        r.add_post("/internal/apple", self.apple_internal)
        r.add_post("/internal/connectors", self.connectors_internal)
        r.add_post("/internal/delegate", self.delegate_internal)
        from . import nodes
        nodes.add_routes(r, self)                           # your other computers (nodes.py)
        r.add_get("/api/connectors", self.connectors_list)
        r.add_get("/api/connectors/directory", self.connectors_directory)
        r.add_get("/api/connectors/{cid}/about", self.connectors_about)
        r.add_post("/api/connectors/add", self.connectors_add)
        r.add_post("/api/connectors/{cid}/{op:start|token|link|open|disconnect|refresh}", self.connectors_op)
        r.add_get("/connect/callback", self.connectors_callback)
        r.add_get("/api/connectors/{cid}/icon", self.connectors_icon)
        r.add_get("/api/browser/shot", self.browser_shot)
        r.add_get("/api/browser/taskshot", self.browser_taskshot)
        r.add_get("/chrome/link", self.chrome_link)
        r.add_get("/api/chrome", self.chrome_view)
        r.add_get("/api/chrome/shot", self.chrome_shot)
        r.add_post("/api/chrome/act", self.chrome_act)
        r.add_get("/api/chrome/live", self.chrome_live)
        r.add_post("/api/chrome/hold", self.chrome_hold)
        r.add_get("/api/chrome/url", self.chrome_url)
        r.add_get("/api/chrome/sites", self.chrome_sites)
        r.add_post("/api/chrome/sites", self.chrome_sites)
        r.add_delete("/api/chrome/sites", self.chrome_sites)
        r.add_post("/api/chrome", self.chrome_set)
        r.add_get("/api/browser/reader", self.browser_reader)
        r.add_post("/api/browser/act", self.browser_act)
        r.add_get("/api/browser/state", self.browser_state)
        r.add_post("/api/browser/arm", self.browser_arm)
        r.add_post("/api/browser/save_login", self.browser_save_login)
        r.add_post("/api/browser/handoff", self.browser_handoff)
        r.add_post("/api/browser/sound", self.browser_sound)
        r.add_post("/api/browser/passkey", self.browser_passkey)
        r.add_post("/api/browser/tabs", self.browser_tabs)
        r.add_post("/api/browser/tap", self.browser_tap)
        r.add_post("/api/browser/keys", self.browser_keys)
        r.add_post("/api/browser/scroll", self.browser_scroll)
        r.add_post("/api/browser/view", self.browser_view)
        r.add_get("/api/browser/frame", self.browser_frame)
        r.add_get("/api/browser/otp", self.browser_otp)
        r.add_post("/api/browser/window-site", self.browser_window_site)
        r.add_post("/api/browser/open", self.browser_open)
        r.add_post("/api/browser/signin", self.browser_signin)
        r.add_post("/api/browser/card", self.browser_card)
        r.add_post("/api/browser/signin_saved", self.browser_signin_saved)
        r.add_get("/api/browser/sso", self.browser_sso_options)
        r.add_post("/api/browser/sso", self.browser_sso)
        r.add_post("/api/browser/code", self.browser_code)
        r.add_get("/api/sites/popular", self.sites_popular)
        r.add_get("/api/report/details", self.report_details)
        r.add_post("/api/report/scrub", self.report_scrub)
        r.add_get("/api/travel", self.travel_view)
        r.add_get("/api/purchases", self.purchases_view)
        r.add_get("/api/food", self.food_view)
        r.add_post("/api/prefs/{kind}", self.prefs_save)
        r.add_post("/api/lifestyle/refresh", self.lifestyle_refresh)
        r.add_post("/api/travel", self.travel_save)
        r.add_post("/api/travel/{tid}/pack", self.travel_pack)
        r.add_post("/api/travel/{tid}/packai", self.travel_packai)
        r.add_delete("/api/travel/{tid}", self.travel_remove)
        r.add_get("/api/goals", self.goals_list)
        r.add_get("/api/ctabs", self.ctabs_list)
        r.add_post("/api/ctabs", self.ctabs_save)
        r.add_post("/api/ctabs/draft", self.ctabs_draft)
        r.add_get("/api/ctabs/{tid}", self.ctabs_view)
        r.add_post("/api/ctabs/{tid}/state", self.ctabs_state)
        r.add_delete("/api/ctabs/{tid}", self.ctabs_remove)
        r.add_post("/api/goals", self.goals_add)
        r.add_post("/api/goals/{gid}/done", self.goals_done)
        r.add_post("/api/goals/{gid}/check", self.goals_check)
        r.add_post("/api/goals/suggest", self.goals_suggest)
        r.add_get("/api/send-from", self.send_from_view)
        r.add_post("/api/send-from", self.send_from_set)
        r.add_get("/api/people", self.people_view)
        r.add_post("/api/people/refresh", self.people_refresh)
        r.add_post("/api/people/contacts", self.people_contacts)
        r.add_get("/api/people/photo/{cid}", self.people_photo)
        r.add_post("/api/people/invite", self.people_invite)
        r.add_post("/api/people/remind", self.people_remind)
        r.add_get("/api/people/groups", self.group_list)
        r.add_post("/api/people/groups", self.group_add)
        r.add_get("/api/people/groups/{gid}", self.group_view)
        r.add_post("/api/people/groups/{gid}/send", self.group_send)
        r.add_post("/api/people/groups/{gid}", self.group_edit)
        r.add_post("/api/people/{key}/catchup", self.people_catchup)
        r.add_post("/api/people/{key}", self.people_update)
        r.add_get("/api/mirror", self.mirror_view)
        r.add_post("/api/mirror/now", self.mirror_now)
        r.add_post("/api/mirror/reveal", self.mirror_reveal)
        r.add_post("/api/goals/{gid}", self.goals_update)
        r.add_post("/api/goals/{gid}/plan", self.goals_plan)
        r.add_delete("/api/goals/{gid}", self.goals_remove)
        r.add_get("/api/logins", self.logins_list)
        r.add_post("/api/logins", self.logins_save)
        r.add_post("/api/logins/import", self.logins_import)
        r.add_get("/api/wallet", self.wallet_view)
        r.add_post("/api/wallet", self.wallet_add)
        r.add_post("/api/wallet/prefer", self.wallet_prefer)
        r.add_post("/api/wallet/scan", self.wallet_scan)
        r.add_post("/api/wallet/{cid}/{act:remove|default|limits}", self.wallet_act)
        r.add_post("/api/logins/keep", self.logins_keep)
        r.add_delete("/api/logins/{lid}", self.logins_remove)
        r.add_post("/api/logins/{lid}/reveal", self.logins_reveal)
        r.add_post("/api/logins/{lid}/auto", self.logins_auto)
        r.add_get("/api/site-icon/{site}", self.site_icon)
        r.add_get("/api/mac-icon/{key}", self.mac_icon)
        r.add_get("/api/voice/settings", self.voice_settings)
        r.add_post("/api/voice/settings", self.set_voice_settings)
        r.add_get("/api/voice/models", self.voice_models)
        r.add_post("/api/voice/models", self.set_voice_models)
        r.add_get("/api/profile", self.get_profile)
        r.add_post("/api/profile", self.set_profile)
        r.add_post("/api/profile/name", self.set_name)
        r.add_post("/api/profile/address", self.set_address)
        r.add_get("/api/contacts/me", self.contacts_me)
        r.add_post("/api/contacts/import", self.contacts_import)
        r.add_post("/api/contacts/auto", self.contacts_auto)
        r.add_get("/api/profile/file", self.profile_file)
        r.add_post("/api/verify/start", self.verify_start)
        r.add_post("/api/verify/check", self.verify_check)
        r.add_delete("/api/verify/{kind}", self.verify_remove)
        r.add_post("/api/vault", self.vault_add)
        r.add_get("/api/circle", self.circle_view)
        r.add_post("/api/passport/read", self.passport_read)
        r.add_post("/api/passport/save", self.passport_save)
        r.add_post("/api/circle", self.circle_add)
        r.add_post("/api/circle/{pid}", self.circle_op)
        r.add_delete("/api/circle/{pid}", self.circle_op)
        r.add_delete("/api/vault/{key}", self.vault_remove)
        r.add_post("/api/vault/{key}/reveal", self.vault_reveal)
        r.add_get("/api/screen", self.screen_shot)
        r.add_get("/api/mac/status", self.mac_status)
        r.add_post("/api/control/start", self.control_start)
        r.add_post("/api/control/input", self.control_input)
        r.add_post("/api/control/end", self.control_end)
        r.add_get("/api/control", self.control_state)
        r.add_get("/api/control/asks", self.control_asks)
        r.add_post("/api/control/allow", self.control_allow)
        r.add_delete("/api/devices/{did}", self.drop_device)
        r.add_post("/api/passkey/challenge", self.passkey_challenge)
        r.add_post("/api/passkey/register", self.passkey_register)
        r.add_post("/api/passkey/unlock", self.passkey_unlock)
        r.add_post("/api/passkey/facekey", self.passkey_facekey)
        r.add_post("/api/passkey/faceunlock", self.passkey_faceunlock)
        r.add_delete("/api/passkey", self.passkey_remove)
        r.add_get("/api/push/key", self.push_key)
        r.add_post("/api/push/subscribe", self.push_subscribe)
        r.add_post("/api/push/unsubscribe", self.push_unsubscribe)
        r.add_get("/api/setup/jobs/{jid}", self.setup_job)
        r.add_get("/api/setup/jobs", self.setup_jobs)
        r.add_post("/api/setup/jobs/{jid}/input", self.setup_job_input)
        # chats
        r.add_get("/api/state", self.state)
        r.add_get("/api/chats", self.list_chats)
        r.add_post("/api/chats", self.create_chat)
        r.add_post("/api/chats/main", self.set_main_chat)
        r.add_get("/api/chats/{cid:\\d+}", self.get_chat)
        r.add_post("/api/chats/{cid:\\d+}/rename", self.rename_chat)
        r.add_post("/api/chats/{cid:\\d+}/seen", self.chat_seen)
        r.add_post("/api/chats/{cid:\\d+}/note", self.chat_note)
        r.add_delete("/api/chats/{cid:\\d+}", self.delete_chat)
        r.add_delete("/api/tasks/{tid:\\d+}", self.delete_task)
        r.add_post("/api/activity/clear", self.clear_activity)
        r.add_get("/api/approvals", self.list_approvals)
        # identity & memory
        r.add_get("/api/identity", self.get_identity)
        r.add_post("/api/identity", self.set_identity)
        r.add_post("/api/identity/onboard", self.onboard)
        r.add_get("/api/start", self.start_status)
        r.add_get("/api/start/accounts", self.start_accounts)
        r.add_post("/api/start/scan", self.start_scan)
        r.add_get("/api/start/scan", self.start_scan_view)
        r.add_post("/api/start/done", self.start_done)
        r.add_post("/api/start/over", self.start_over)
        r.add_post("/api/identity/soul", self.set_soul)
        r.add_post("/api/identity/soul/reset", self.reset_soul)
        r.add_post("/api/memory", self.add_memory)
        r.add_post("/api/memory/{idx:\\d+}", self.edit_memory)
        r.add_delete("/api/memory/{idx:\\d+}", self.delete_memory)
        r.add_post("/api/memory/{idx:\\d+}/confirm", self.confirm_memory)
        r.add_get("/api/privacy", self.privacy_get)
        r.add_get("/api/experience", self.experience_get)
        r.add_delete("/api/experience", self.experience_clear)
        r.add_post("/api/privacy", self.privacy_set)
        # cloud AI with API keys
        r.add_get("/api/ai", self.list_ai)
        r.add_post("/api/ai/{pid}/key", self.set_ai_key)
        r.add_get("/api/ai/{pid}/models", self.ai_models)
        r.add_post("/api/ai/{pid}/model", self.set_ai_model)
        r.add_post("/api/ai/{pid}/test", self.test_ai)
        r.add_delete("/api/ai/{pid}", self.remove_ai)
        r.add_get("/api/localai", self.localai_status)
        r.add_post("/api/localai/use", self.localai_use)
        # voice
        r.add_post("/api/voice", self.transcribe)
        r.add_post("/api/tasks/voice", self.create_voice_task)
        r.add_post("/api/call/start", self.call_start)
        r.add_post("/api/call/audio", self.call_audio)
        r.add_post("/api/call/reply", self.call_reply)
        r.add_post("/api/call/report", self.call_report)
        r.add_post("/api/call/end", self.call_end)
        r.add_post("/api/upload", self.upload)
        r.add_get("/api/uploads/{uid}", self.get_upload)
        r.add_post("/api/share-link", self.share_link)
        r.add_get("/f/{exp:\\d+}/{sig:[0-9a-f]{32}}/{p}", self.short_link)
        return app

    async def start(self) -> None:
        self.site_runner = web.AppRunner(self.app, access_log=None)
        await self.site_runner.setup()
        await web.TCPSite(self.site_runner, "127.0.0.1", self.cfg.web_port).start()
        log.info("web app on http://127.0.0.1:%s", self.cfg.web_port)
        from . import watchdog
        from concurrent.futures import ThreadPoolExecutor
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=48, thread_name_prefix="yolkee"))
        watchdog.start(asyncio.get_running_loop())
        asyncio.get_running_loop().call_later(3, lambda: asyncio.create_task(self._prewarm()))
        self._later(5, lambda: (self.money_loop()))
        self._later(8, lambda: (self._otp_watch()))
        self._later(60, lambda: (self._dev_auto()))
        self._later(120, lambda: (self._update_loop()))
        from . import evals as _evals                      # test the model on this Mac when idle, once per model
        self._later(33, lambda: (_evals.loop(self.core)))
        from . import practice as _practice                # …and let it practise on real requests, doing nothing
        self._later(37, lambda: (_practice.loop(self.core)))
        async def _models_check():                         # once a week: are the suggested local models still listed?
            from . import localai
            await asyncio.sleep(120)
            while True:
                try:
                    await asyncio.to_thread(localai.check_catalog)
                except Exception as e:
                    log.info("model list check skipped: %s", e)
                await asyncio.sleep(86400)
        self._later(45, lambda: (_models_check()))
        from . import context as _context                  # file things away when idle, for fast, connected answers
        self._later(41, lambda: (_context.loop(self.core)))
        identity_mod_own = __import__("yolkee.identity", fromlist=["own_contact"]).own_contact
        self._later(5, lambda: asyncio.to_thread(identity_mod_own))   # your phone/email from this Mac, ready for forms
        from . import drive as _drive                      # files only in iCloud open from Drive (macOS downloads them)
        if not os.environ.get("PYTEST_CURRENT_TEST"):
            log.info("cloud drive downloads: %s", "on" if _drive.allow_cloud_downloads() else "not available")
        try:                                     # the Chrome extension folder, always current with this version
            from . import chrome as _chrome
            _chrome.make_folder(self.cfg.web_port)
            # Chrome not running yet (the Mac just started): start it the way Yolkee does, hidden and with pages that
            # keep drawing out of sight, so the live view works from the first look and nothing pops up later
            if switches.get("chrome_seen") and switches.get("use_chrome") is not False and not os.environ.get("PYTEST_CURRENT_TEST") \
                    and _chrome.chrome_drawing_flags() is None:
                asyncio.get_running_loop().call_later(20, lambda: _chrome.chrome_drawing_flags() is None and
                                                      _chrome.open_chrome("--args", *_chrome.CHROME_FLAGS, back=True))
        except Exception as e:
            log.info("chrome folder: %s", e)
        from . import brief, daily, followups, mailwatch, packages, people, travel
        self._later(9, lambda: (brief.loop(self.core, self._home_changed)))
        self._later(11, lambda: (daily.loop(self.core, self._notify)))
        self._later(13, lambda: (travel.loop(self.core, self._notify)))
        self._later(15, lambda: (followups.loop(self._notify)))
        self._later(16, lambda: (people.birthday_loop(self._notify)))
        from . import onyou
        self._later(18, lambda: (onyou.loop(self._notify)))
        from . import wearables as _wear
        self._later(25, lambda: (_wear.loop()))
        from . import healthday as _hday
        self._later(29, lambda: (_hday.loop(self.core, self._notify)))
        from . import plans as _plans
        self._later(27, lambda: (_plans.loop(self.core, self._notify)))
        from . import podcast as _podcast
        self._later(23, lambda: (_podcast.loop(self.core, self._notify)))
        from . import jobs as _jobs
        self._later(21, lambda: (_jobs.loop(self.core, self._notify)))
        self._later(17, lambda: (packages.loop(self.core, self._notify)))
        from . import lifestyle
        self._later(21, lambda: (lifestyle.loop(self.core)))
        self._later(23, lambda: (self.goals_loop()))
        from . import mirror
        self._later(25, lambda: (mirror.loop(self.core)))
        from . import journal
        self._later(27, lambda: (journal.loop(self.core)))
        from . import briefing
        self._later(19, lambda: (briefing.loop(self.core, self._notify)))
        # Friends is retired: nothing listens for friend messages any more
        from . import prep, style
        self._later(21, lambda: (prep.loop(self.core, self._notify)))
        self._later(23, lambda: (style.loop(self.core)))
        self._later(7, lambda: (mailwatch.loop(self.core, self._mail_alert)))
        from . import moments as _moments                 # what's worth knowing in your mail, said (speakup.py)
        self._later(35, lambda: (_moments.loop(self.core, self._notify)))
        from . import booking as _booking                 # a booking came in: the invite waits for your OK
        self._later(37, lambda: (_booking.invite_loop(self.core, self._notify)))
        from . import mcpdir as _mcpdir                    # the companies' own MCP servers, freshly from the Registry, weekly
        self._later(60, lambda: _mcpdir.loop())
        from . import preset as _preset                    # stores and travel apps that come connected (once)
        self._later(40, lambda: _preset.loop())
        from . import intents as _intents                  # what you're in the middle of, each with a life (over is over)
        self._later(39, lambda: (_intents.loop(self.core, self._notify)))
        from . import textme as _textme
        self._later(31, lambda: (_textme.loop(
            self.core, lambda: self.cfg.web_url or setup_check.saved_phone_url(self.cfg))))
        from . import plugins as _plugins
        self._later(29, lambda: (_plugins.loop(self.core, self._notify)))
        from . import watch as _watch                     # pages you asked Yolkee to keep an eye on
        self._later(31, lambda: (_watch.loop(self._notify)))
        self._later(33, lambda: (self._gate().loop()))   # what waited out your night
        from concurrent.futures import ThreadPoolExecutor
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=48))   # room for slow Mac apps
        asyncio.get_running_loop().run_in_executor(None, self.warm_icons)
        self._later(10, lambda: self._warm_accounts())
        asyncio.get_running_loop().call_later(20, self.warm_site_icons)
        asyncio.get_running_loop().run_in_executor(None, macicons.warm)

    # ------------------------------------------------------------------ instant pages
    async def _swr(self, key: str, fn, ttl: float):
        """Answer at once with the last result and refresh it in the background when it's older than `ttl`, so
        Settings and Accounts open instantly. Only the very first look (right after start) waits."""
        cache = self.__dict__.setdefault("_cache", {})
        c = cache.setdefault(key, {})

        async def refresh():
            try:
                c["v"], c["t"] = await asyncio.to_thread(fn), time.time()
            finally:
                c["busy"] = False
        if "v" in c:
            if time.time() - c["t"] > ttl and not c.get("busy"):
                c["busy"] = True
                asyncio.create_task(refresh())
            return c["v"]
        if c.get("busy"):
            while c.get("busy") and "v" not in c:
                await asyncio.sleep(0.1)
            if "v" in c:
                return c["v"]
        c["busy"] = True
        await refresh()
        return c["v"]

    def _fresh(self, *keys: str) -> None:
        cache = self.__dict__.setdefault("_cache", {})
        for k in keys or list(cache):
            if k.endswith("*"):
                for kk in [x for x in cache if x.startswith(k[:-1])]:
                    cache.pop(kk, None)
            cache.pop(k, None)

    _ts_login_at = 0.0
    _ts_login_v = ""

    def ts_login(self) -> str:
        """The one Tailscale account allowed in, or "" for any device on your network. TAILSCALE_LOGIN wins; otherwise
        the "Only my Tailscale account" switch uses the account this Mac is signed in to. Switched on but not signed in
        to Tailscale: nobody gets in from outside (the Mac itself always can)."""
        if self.cfg.tailscale_login:
            return self.cfg.tailscale_login
        if not switches.get("tailscale_lock"):
            return ""
        if time.time() - self._ts_login_at > 60:
            from . import macs
            self._ts_login_v = macs.self_login() or "-no-tailscale-account-"
            self._ts_login_at = time.time()
        return self._ts_login_v

    def _idle(self) -> bool:
        """Nothing is running or waiting for you: the only time Yolkee may restart itself."""
        return not any(r["status"] in ("queued", "running", "awaiting_approval") for r in self.core.db.recent_tasks(50))

    async def _update_loop(self) -> None:
        """Look for a new version every few hours (not only when a window is open). In Automatic mode, install it when
        nothing is running; otherwise the Updates row and a dot on the tab tell you, and you tap."""
        from . import updater
        while True:
            wait = 6 * 3600
            try:
                if updater.mode() != "off" and updater.feed_url():
                    info = await asyncio.to_thread(updater.check)
                    if info["available"] and updater.mode() == "auto":
                        if self._idle():
                            log.info("installing Yolkee %s", info["latest"])
                            await asyncio.to_thread(updater.install, info, lambda m: None)
                            return
                        wait = 1800                                  # busy: try again soon
            except Exception as e:
                log.info("update check: %s", e)
                wait = 1800
            await asyncio.sleep(wait)

    def _later(self, delay: float, make) -> None:
        """Start a background job `delay` seconds after setup is finished. Until then nothing touches Mail, Calendar,
        Contacts or Messages, so a new Mac asks for each permission only when you tap Allow in setup, not in a row."""
        async def go():
            from . import start
            while not start.done(self.core.db):
                await asyncio.sleep(3)
            await asyncio.sleep(delay)
            await make()
        t = asyncio.create_task(go())
        self._bg = getattr(self, "_bg", set())
        self._bg.add(t)                                   # kept, so it isn't collected while it waits
        t.add_done_callback(self._bg.discard)

    async def _prewarm(self) -> None:
        from . import accounts, perms, sites
        try:
            await asyncio.to_thread(sites.tidy_private)
        except Exception as e:
            log.info("tidy private: %s", e)
        from . import brief, money, start, usage
        if not start.done(self.core.db):                  # a new Mac: nothing that reads Mail or Calendar yet
            return
        for key, fn, ttl in (("home", lambda: brief.view(self.core.identity), 45), ("money", money.overview, 60),
                             ("knowledge", self.core.identity.knowledge, 300), ("usage", usage.summary, 60),
                             ("setup", lambda: setup_check.run_checks(self.cfg), 20), ("perms", perms.status, 15),
                             ("google", accounts.google, 60)):
            try:
                await self._swr(key, fn, ttl)
            except Exception:
                pass

    async def stop(self) -> None:
        if self.site_runner:
            await self.site_runner.cleanup()

    # ------------------------------------------------------------------ security
    def authed(self, request: web.Request) -> bool:
        tok = request.cookies.get(COOKIE, "")
        return bool(tok) and self.core.db.check_session(tok, SESSION_MAX_AGE)

    def host_ok(self, request: web.Request) -> bool:
        """Only our own names: blocks DNS-rebinding pages in a browser on this Mac."""
        host = (request.host or "").lower()
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
        if name in ("127.0.0.1", "localhost", "[::1]"):
            return True
        allowed = {(self.cfg.web_url or "").split("://")[-1].rstrip("/").lower(),
                   setup_check.saved_phone_url(self.cfg).split("://")[-1].rstrip("/").lower()}
        return name in allowed or (name.endswith(".ts.net") and "Tailscale-User-Login" in request.headers)

    @web.middleware
    async def security_mw(self, request: web.Request, handler):
        if "Tailscale-Funnel-Request" in request.headers:   # Funnel makes a port public: never serve it that way
            return web.json_response({"error": "Yolkee is private to your Tailscale network, not the public internet."}, status=403)
        if not self.host_ok(request):
            return web.json_response({"error": "Unknown host"}, status=421)
        ts_user = request.headers.get("Tailscale-User-Login")
        only = self.ts_login()
        if only and not self.on_mac(request) and (not ts_user or ts_user.lower() != only.lower()):
            return web.json_response({"error": "This Tailscale account isn't allowed."}, status=403)
        if request.path == "/chrome/link":                 # the Yolkee extension in your Chrome (checks its key itself)
            if request.remote not in ("127.0.0.1", "::1") or "X-Forwarded-For" in request.headers or \
                    not request.headers.get("Origin", "").startswith("chrome-extension://"):
                self.chrome.tried("origin")
                return web.json_response({"error": "Forbidden"}, status=403)
            return await handler(request)
        if request.path.startswith("/f/") and request.method == "GET":
            return await handler(request)                 # a five-minute link to one file: its signature is checked there
        if request.path in ("/node/join", "/node/link"):  # another computer: its one-time code or its own key, checked there
            return await handler(request)
        if request.path.startswith("/internal/"):
            if request.remote not in ("127.0.0.1", "::1") or "X-Forwarded-For" in request.headers or \
                    not secrets.compare_digest(request.headers.get("X-Yolkee-Internal", ""), self.internal):
                return web.json_response({"error": "Forbidden"}, status=403)
            return await handler(request)
        if (request.path.startswith("/hook/ask-shortcut/") and request.method == "GET") or \
                (request.path.startswith("/hook/ask/") and request.method == "POST"):
            return await handler(request)                 # Siri's Shortcut: its own secret link, checked there
        if request.path.startswith(("/hook/health-shortcut/", "/hook/health-setup/")) and request.method == "GET":
            return await handler(request)                 # one-time download link for the Shortcut file
        if request.path.startswith("/hook/health/") and request.method == "POST":
            return await handler(request)                 # the Health Shortcut: its own secret link, checked there
        if request.path == "/connect/callback" and request.method == "GET":
            return await handler(request)                 # back from an app's sign-in page: checked by its one-time state
        if request.path not in PUBLIC:
            if not self.authed(request):
                # the page forgets what it kept of your data (offline copies) by itself; your settings on this phone
                # (location, sounds, appearance…) stay, so signing in again never means setting it all up again
                return web.json_response({"error": "Please sign in."}, status=401)
            if request.method != "GET" and request.headers.get("X-Yolkee") != "1":
                return web.json_response({"error": "Missing request header."}, status=403)
            if self.locked(request) and request.path not in LOCK_OK:
                return web.json_response({"error": "Locked. Unlock with Face ID.", "locked": True}, status=423)
        t0 = time.time()
        loop = asyncio.get_running_loop()

        def still(n):
            log.warning("still waiting after %ss: %s %s", n, request.method, _log_path(request.path))
            if n >= 20:
                from . import watchdog
                watchdog.dump(f"{request.path} pending {n}s")
        timers = [] if request.path in ("/api/stream", "/api/chrome/live") or "/chunk" in request.path or request.path.startswith("/hook/") else \
            [loop.call_later(8, still, 8), loop.call_later(20, still, 20)]
        try:
            resp = await handler(request)
        except json.JSONDecodeError:                         # a body that isn't JSON: a clear 400, not a crash
            resp = web.json_response({"error": "That request wasn't readable."}, status=400)
        except AttributeError as e:                          # JSON that isn't an object where one was expected
            if "object has no attribute 'get'" not in str(e):
                raise
            resp = web.json_response({"error": "That request wasn't readable."}, status=400)
        finally:
            for tm in timers:
                tm.cancel()
        if request.method != "GET" and request.path.startswith("/api/") and request.path != "/api/chrome/act" \
                and getattr(resp, "status", 500) < 400:   # what you type into a page (a password) is never journaled
            await self._journal(request)                     # learning from you: what you did, as one plain line
        took = time.time() - t0
        if took > 1.5 and request.path.startswith("/api/") and request.path not in ("/api/stream", "/api/chrome/live") and "/chunk" not in request.path:
            log.info("slow: %s %s took %.1fs", request.method, _log_path(request.path), took)      # so slowness can be found and fixed
        if (type(resp) is web.Response and resp.body and len(resp.body) > 2048 and "Content-Encoding" not in resp.headers
                and "gzip" in request.headers.get("Accept-Encoding", "")
                and (resp.content_type or "").startswith(("application/json", "text/"))):
            resp.enable_compression(web.ContentCoding.gzip)   # big answers travel compressed
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["X-Frame-Options"] = "DENY"
        if request.path.startswith(("/api/files/", "/api/uploads/", "/api/file/", "/api/health/records/", "/api/report", "/f/")):
            pdf = (resp.content_type or "") == "application/pdf"     # a sandboxed PDF shows blank in Chrome's viewer
            resp.headers["Content-Security-Policy"] = ("default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
                                                       + ("" if pdf else "; sandbox"))
        if request.path in ("/", "/login", "/setup"):
            resp.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.plaid.com; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob: https:; media-src 'self' data: blob:; "
                f"connect-src 'self' wss://{request.host} ws://{request.host}; "     # the live view's link (older Safari)
                "frame-src https://cdn.plaid.com; frame-ancestors 'none'")
        return resp

    # ------------------------------------------------------------------ static
    async def _journal(self, request: web.Request) -> None:
        from . import journal
        try:
            body = None
            if request.content_type == "application/json" and (request.content_length or 0) < 40_000 and request.body_exists:
                body = await request.json()
            line = journal.describe(request.method, request.path, body)
            if line:
                await asyncio.to_thread(journal.record, line)
        except Exception:
            pass

    _page = {"mtime": 0.0, "raw": b"", "gz": b"", "etag": "", "tag": ""}

    def _page_bytes(self) -> dict:
        """The app page, compressed once per change (≈1 MB → ≈0.3 MB), so phones open it fast even far from home."""
        import gzip
        import hashlib
        f = STATIC / "index.html"
        color = (self.core.identity.fields().get("color") or "yellow")
        mt = (f.stat().st_mtime, color)
        if self._page["mtime"] != mt:
            raw = f.read_bytes()
            try:      # the Home Screen icon rides inside the page: iOS never needs the Mac at that moment (no more "Y")
                import base64
                from . import icons
                uri = "data:image/png;base64," + base64.b64encode(icons.recolor("apple-touch-icon.png", color)).decode()
                raw = raw.replace(b'<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">',
                                  b'<link rel="apple-touch-icon" sizes="180x180" href="' + uri.encode() + b'">', 1)
            except Exception as e:
                log.info("home screen icon not inlined: %s", e)
            tag = hashlib.sha256(raw).hexdigest()[:20]
            raw = raw.replace(b'<meta charset="utf-8">', b'<meta charset="utf-8"><meta name="yolkee-page" content="' +
                              tag.encode() + b'">', 1)            # the page knows which one it is: phones catch up
            self._page.update(mtime=mt, raw=raw, gz=gzip.compress(raw, 9), etag='"' + tag + '"', tag=tag)
        return self._page

    async def index(self, request: web.Request) -> web.StreamResponse:
        pg = await asyncio.to_thread(self._page_bytes)
        h = {"Cache-Control": "no-cache", "ETag": pg["etag"], "Vary": "Accept-Encoding"}
        if request.headers.get("If-None-Match") == pg["etag"]:
            return web.Response(status=304, headers=h)       # unchanged: nothing to download
        if "gzip" in request.headers.get("Accept-Encoding", ""):
            return web.Response(body=pg["gz"], content_type="text/html", charset="utf-8", headers={**h, "Content-Encoding": "gzip"})
        return web.Response(body=pg["raw"], content_type="text/html", charset="utf-8", headers=h)

    def warm_icons(self) -> None:
        """Make the Home Screen icons ahead of time, so adding Yolkee to the Home Screen shows Yolkee at once."""
        from . import icons
        color = (self.core.identity.fields().get("color") or "yellow")
        for name in ("apple-touch-icon.png", "icon-192.png", "icon-512.png"):
            try:
                icons.recolor(name, color)
            except Exception as e:
                log.info("icon %s: %s", name, e)

    async def _warm_accounts(self) -> None:
        """Look up the Mac's Google accounts once early, so Accounts opens instantly."""
        from . import accounts
        try:
            await self._swr("google", accounts.google, 60)
        except Exception as e:
            log.info("accounts warm: %s", e)

    def warm_site_icons(self) -> None:
        """Fetch the apps' and websites' icons in the background once, so Accounts and Connections open with them."""
        from . import connectors
        for c in connectors.CATALOG:
            connectors.fetch_later("app", c["id"])
        for site in ("amazon.com", "starbucks.com", "ubereats.com", "doordash.com", "instacart.com", "uber.com", "lyft.com",
                     "target.com", "walmart.com", "costco.com", "airbnb.com", "booking.com", "expedia.com", "delta.com",
                     "united.com", "chipotle.com", "cvs.com", "netflix.com", "spotify.com", "apple.com",
                     "wechat.com", "xiaohongshu.com", "instagram.com", "whatsapp.com", "facebook.com", "messenger.com",
                     "x.com", "threads.net"):
            connectors.fetch_later("site", site)

    def icon_file(self, name: str):
        """The Home Screen icon in the colour you picked (re-add Yolkee to the Home Screen to see a new colour)."""
        async def h(request: web.Request) -> web.Response:
            from . import icons
            data = await asyncio.to_thread(icons.recolor, name, (self.core.identity.fields().get("color") or "yellow"))
            return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "public, max-age=3600"})
        return h

    def static_file(self, name: str, ctype: str):
        async def h(request: web.Request) -> web.StreamResponse:
            resp = web.FileResponse(STATIC / name)
            resp.content_type = ctype
            if name == "sw.js":
                resp.headers["Cache-Control"] = "no-cache"
            return resp
        return h

    # ------------------------------------------------------------------ sign-in
    async def ping(self, request: web.Request) -> web.Response:
        authed = self.authed(request)
        from . import devmode
        job = self.__dict__.get("_dev_job") or {}
        upd = ({"kind": job.get("kind"), "step": job.get("step", ""), "pct": job.get("pct", 0), "at": job.get("at", 0)}
               if authed and job and not job.get("done") else None)            # an update going on: everyone sees how far
        from . import macs
        you = {"role": macs.role(self.core.db), "mac": await asyncio.to_thread(macs.model)}   # your other Macs ask this
        return web.json_response({"ok": True, "yolkee": you, "authed": authed, "locked": authed and self.locked(request, touch=False),
                                  **({"build": devmode.build_id()} if authed else {}), **({"upd": upd} if upd else {})})

    def locked(self, request: web.Request, touch: bool = True) -> bool:
        """Face ID is on for this device and it hasn't been unlocked recently."""
        tok = request.cookies.get(COOKIE, "")
        row = self.core.db.session(tok)
        if not row or not row["passkey"]:
            return False
        now = time.time()
        if (row["unlocked_until"] or 0) < now:
            return True
        if touch:
            self.core.db.update_session(tok, unlocked_until=now + LOCK_IDLE)
        return False

    async def login(self, request: web.Request) -> web.Response:
        now = time.time()
        # A JSON body only: a web page can't send that to this address without the browser asking first (and Yolkee
        # never says yes), so no page you visit can fill up the wrong-code limit and lock you out.
        if not (request.content_type or "").startswith("application/json"):
            return web.json_response({"error": "That request wasn't readable."}, status=415)
        who = (request.remote or "") if request.remote in ("127.0.0.1", "::1") and "Tailscale-User-Login" not in request.headers \
            else (request.headers.get("Tailscale-User-Login") or request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
                  or (request.remote or ""))           # one device guessing never locks out the others
        self.failed_logins = [(t, w) for t, w in self.failed_logins if now - t < 600]
        if sum(1 for t, w in self.failed_logins if w == who) >= 10 or len(self.failed_logins) >= 200:
            return web.json_response({"error": "Too many attempts. Try again in 10 minutes."}, status=429)
        try:
            body = await request.json()
        except Exception:
            body = {}
        code = str(body.get("code", "")).strip()
        if not code:
            return web.json_response({"error": "That code is wrong or expired. Get a new one from your Mac."}, status=400)
        if not self.core.db.use_login_code(code):
            self.failed_logins.append((now, who))
            return web.json_response({"error": "That code is wrong or expired. Get a new one from your Mac."}, status=400)
        token = secrets.token_urlsafe(32)
        device = re.sub(r"[^\w ·()'-]", "", str(body.get("device", "")))[:40] or device_name(request.headers.get("User-Agent", ""))
        if device.startswith("This Mac") and self.on_mac(request):
            self.core.db.drop_sessions_named(device)      # each app launch signs in again: keep one entry
        locked = [r for r in self.core.db.list_sessions() if r["passkey"]]
        before = next((r for r in locked if r["name"] == device), None) or \
            (None if self.on_mac(request) else (locked[0] if locked else None))
        self.core.db.add_session(token, request.headers.get("User-Agent", ""), device)
        if before is not None:                            # Face ID Lock is on: a new sign-in starts locked too (whoever
            self.core.db.update_session(token, passkey=before["passkey"], unlocked_until=0)   # holds the phone needs Face ID)
        out = {"ok": True}
        if body.get("pair"):
            # Safari and the Home Screen app keep separate sign-ins on iPhone. Give the Home Screen copy its own
            # one-time code; it rides along in the app's start address (see manifest()).
            home = secrets.token_urlsafe(16)
            self.core.db.add_login_code(home, ttl=3600)
            out["home_code"] = home
        resp = web.json_response(out)
        secure = request.headers.get("X-Forwarded-Proto") == "https" or request.host.endswith(".ts.net")
        resp.set_cookie(COOKIE, token, max_age=SESSION_MAX_AGE, httponly=True, samesite="Strict", secure=secure, path="/")
        return resp

    async def manifest(self, request: web.Request) -> web.Response:
        data = json.loads((STATIC / "manifest.webmanifest").read_text())
        code = request.query.get("code", "")
        if re.fullmatch(r"[A-Za-z0-9_-]{8,40}", code):
            data["start_url"] = f"/?code={code}"
        resp = web.json_response(data, content_type="application/manifest+json")
        resp.headers["Cache-Control"] = "no-store"
        return resp

