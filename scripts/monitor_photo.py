"""Photo probe with one bounded page retry; no network activity on import."""
def inspect_photo(page, artist):
    card=page.locator("#"+artist)
    card.scroll_into_view_if_needed(timeout=8000)
    # A provider may fail and the frontend replaces the image with a source
    # link. A visible fallback is useful, but is NOT a successful image test.
    img=card.locator("img.artist-photo")
    img.wait_for(state="visible",timeout=10000)
    page.wait_for_function("(id)=>{const i=document.querySelector('#'+id+' img.artist-photo');return i&&i.complete&&i.naturalWidth>0}",arg=artist,timeout=10000)
    data=img.evaluate("i=>({url:i.currentSrc,w:i.naturalWidth,h:i.naturalHeight})")
    credit=card.locator(".photo-credit").inner_text(timeout=3000).strip()
    if not credit or data["w"]<160 or data["h"]<160:
        raise ValueError("Credit missing or image too small")
    return data

def record_photo_result(record,artist,data,retried=False):
    record("photo",artist,"ok",f"{data['w']}×{data['h']}; credit present"+("; recovered on one reload" if retried else ""),data["url"])

def verify_photo_retry(page, failures, record, inspect=inspect_photo):
    # Retry a single top-level reload, not the third-party host repeatedly.
    # Preserve the initial failure as a retry signal; persistent failures
    # still fail the job. No fixture/media replacement or TLS bypass.
    if not failures:
        return
    try:
        page.reload(wait_until="domcontentloaded",timeout=45000)
        page.wait_for_selector("#cards article",timeout=15000)
    except Exception as e:
        for artist in failures:record("photo",artist,"fail","Retry navigation failed: "+str(e))
        return
    for artist in failures:
        try:record_photo_result(record,artist,inspect(page,artist),True)
        except Exception as e:record("photo",artist,"fail","Failed after one reload: "+str(e))
