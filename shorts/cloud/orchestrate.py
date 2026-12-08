MAX_SHORTS_PER_DAY = int(os.environ.get('MAX_SHORTS_PER_DAY', '2').strip() or '2')


def count_uploaded_today_ist(yt):
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime('%Y-%m-%d')

    def _fetch():
        reset_client_sockets(yt)
        resp = yt.playlistItems().list(
            part='snippet,contentDetails',
            playlistId=CHANNEL_UPLOADS_PL,
            maxResults=15,
        ).execute()
        vids = [it['contentDetails']['videoId'] for it in resp.get('items', [])]
        if not vids:
            return []
        details = yt.videos().list(part='snippet,contentDetails,status', id=','.join(vids)).execute()
        return details.get('items', [])

    items = retry_op(_fetch, label='YouTube recent uploads check', attempts=4, base_delay=4.0)
    count = 0
    for v in items:
        if v.get('status', {}).get('privacyStatus') == 'private':
            continue
        pub_utc = datetime.fromisoformat(v['snippet']['publishedAt'].replace('Z', '+00:00'))
        pub_ist = pub_utc.astimezone(IST).strftime('%Y-%m-%d')
        dur = v['contentDetails'].get('duration', '')
        m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur)
        secs = (int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0
        if pub_ist == today_str and secs < 180:
            count += 1
    return count
