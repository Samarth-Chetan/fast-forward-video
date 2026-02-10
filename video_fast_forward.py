import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

URL = "https://umich.instructure.com/courses/830168/assignments/3064122"

PLAYBACK_RATE = 10.0          
ARROW_PER_SECOND = 8         
USE_ARROW_SKIP = False       # set True if seeking is allowed and you really want it

driver = webdriver.Chrome()
driver.get(URL)
wait = WebDriverWait(driver, 60)

print("Log in manually if prompted. When the video page is fully loaded, come back here.")
input("Press ENTER to start (browser will stay open; stop script anytime with Ctrl+C)...")

def find_video_anywhere():
    # Try top-level first
    vids = driver.find_elements(By.TAG_NAME, "video")
    if vids:
        return vids[0], None

    # If not found, scan iframes and try inside
    iframes = driver.find_elements(By.TAG_NAME, "iframe")
    for i, frame in enumerate(iframes):
        try:
            driver.switch_to.default_content()
            driver.switch_to.frame(frame)
            vids = driver.find_elements(By.TAG_NAME, "video")
            if vids:
                return vids[0], i
        except Exception:
            continue

    driver.switch_to.default_content()
    return None, None

def set_speed(video, rate):
    driver.execute_script("arguments[0].playbackRate = arguments[1];", video, rate)

def is_video_ended(video):
    try:
        return driver.execute_script("return arguments[0].ended === true;", video)
    except Exception:
        return False

def checkpoint_like_overlay_present():
    """
    We avoid trying to 'push through' checkpoints.
    This just detects common overlay patterns; if it triggers, we pause the automation.
    """
    driver.switch_to.default_content()
    # broad, non-specific heuristics (Canvas varies a lot)
    keywords = ["quiz", "checkpoint", "question", "continue", "resume"]
    overlays = driver.find_elements(By.XPATH, "//*[self::div or self::section or self::aside][contains(@style,'display') or @role='dialog']")
    text_hits = 0
    for el in overlays[:20]:
        try:
            t = (el.text or "").lower()
            if any(k in t for k in keywords) and len(t) < 4000:
                text_hits += 1
        except Exception:
            pass
    return text_hits > 0

video, frame_index = find_video_anywhere()
if not video:
    raise RuntimeError("Could not find a <video> element. Make sure you're on the actual video playback page.")

# Click to focus
try:
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", video)
    time.sleep(0.2)
    video.click()
except Exception:
    pass

# Set playback speed
set_speed(video, PLAYBACK_RATE)
print(f"Playback rate set to {PLAYBACK_RATE}x.")

# Main loop: keep browser open, keep enforcing speed, optionally skip
try:
    last_speed_set = 0
    while True:
        # If something like a checkpoint pops, pause automation so you can answer
        if checkpoint_like_overlay_present():
            print("Checkpoint / dialog detected. Automation paused. Answer it, then press ENTER to continue.")
            input()
            # Re-find video (DOM may have changed)
            driver.switch_to.default_content()
            video, frame_index = find_video_anywhere()
            if video:
                try:
                    video.click()
                except Exception:
                    pass
                set_speed(video, PLAYBACK_RATE)
            continue

        # Re-acquire video occasionally in case the player reloads
        if time.time() - last_speed_set > 3:
            driver.switch_to.default_content()
            video, frame_index = find_video_anywhere()
            if video:
                if frame_index is not None:
                    driver.switch_to.default_content()
                    driver.switch_to.frame(driver.find_elements(By.TAG_NAME, "iframe")[frame_index])
                set_speed(video, PLAYBACK_RATE)
                last_speed_set = time.time()

        if video and is_video_ended(video):
            print("Video ended. Leaving browser open; you can close it yourself.")
            while True:
                time.sleep(999)

        if USE_ARROW_SKIP:
            # Only do this if the player allows seeking
            try:
                active = driver.switch_to.active_element
                active.send_keys(Keys.ARROW_RIGHT)
            except Exception:
                pass
            time.sleep(1 / ARROW_PER_SECOND)
        else:
            time.sleep(0.25)

except KeyboardInterrupt:
    print("\nStopped by user (Ctrl+C). Browser left open.")
    while True:
        time.sleep(999)
