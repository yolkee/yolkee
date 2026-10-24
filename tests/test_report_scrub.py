"""Report a Problem: what goes into the GitHub link can't name you or reach your Mac."""


def test_scrub_takes_out_names_hosts_paths_and_links():
    from yolkee import report_bug as r
    t = r.scrub("Ana's mail from ana@x.org failed at https://my-mac.tail1234.ts.net:8787/api?x=1 in "
                "/Users/ana/Documents/Ana Taxes.pdf; call +1 617 555 0199; lab lab.example.edu", ["Ana"])
    for bad in ("Ana", "ana@", "ts.net", "/Users", "617", "example.edu", "8787"):
        assert bad not in t, (bad, t)


def test_log_lines_keep_only_plain_words():
    from yolkee import report_bug as r
    out = r._log_line("2026-10-19 18:21:49,961 WARNING chrome: connected (ana@gmail.com) calendar 'Team Room' TimeoutError")
    assert out.startswith("WARNING") and "TimeoutError" in out and "Grass" not in out and "@" not in out
