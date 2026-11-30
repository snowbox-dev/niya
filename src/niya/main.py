import argparse
import json
import logging
import os
import urllib.request

from dotenv import load_dotenv

from niya.conversation import Conversation
from niya.debug import DailyFileHandler, pretty
from niya.tools import TOOLS, run_tool

load_dotenv()

# 這個檔案專用的記錄器。__name__ 是這個檔案的名字（niya.main），會出現在每一行 log 的開頭
logger = logging.getLogger(__name__)

# 除錯紀錄放哪個資料夾。路徑是從「執行指令時所在的資料夾」算起
LOG_DIR = "logs"

# 一輪問答結束後畫的橫線，聊天畫面和 log 檔都用同一條
SEPARATOR = "----------------------------------------"

MODEL = "claude-haiku-5-5"
URL = "https://api.anthropic.com/v1/messages"


def call_model(conversation):
    body = {
        "model": MODEL,
        "max_tokens": 10000,
        "tools": TOOLS,
        "messages": conversation.messages,
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2026-10-21",
            "Content-Type": "application/json",
        },
    )

    # 這行一直留著：平常不會記，啟動時加 --debug 才會寫進 log 檔
    logger.debug("送給模型的內容：\n" + pretty(body))

    with urllib.request.urlopen(request) as response:
        reply = json.load(response)

    logger.debug("模型回覆的內容：\n" + pretty(reply))

    return reply


def ask(conversation, question):
    conversation.add_user(question)

    while True:
        reply = call_model(conversation)

        conversation.add_assistant(reply["content"])

        if reply["stop_reason"] != "tool_use":
            break

        tool_results = []
        for block in reply["content"]:
            if block["type"] == "tool_use":
                print(
                    "（使用工具："
                    + block["name"]
                    + " "
                    + json.dumps(block["input"], ensure_ascii=False)
                    + "）"
                )
                tool_result = {
                    "type": "tool_result",
                    "tool_use_id": block["id"],
                }

                # 工具可能會失敗（沒網路、搜尋額度用完…）。失敗時不讓程式當掉，
                # 而是把錯誤訊息當成工具結果交回給模型，讓它自己決定接下來怎麼辦。
                # except Exception 接得住一般的錯誤，但不會攔下 Ctrl+C
                try:
                    tool_result["content"] = run_tool(block["name"], block["input"])
                except Exception as error:
                    # 錯誤的種類加上說明，例如「HTTPError: HTTP Error 429: Too Many Requests」
                    message = type(error).__name__ + ": " + str(error)
                    print("（工具出錯：" + message + "）")

                    # exc_info=True：把錯誤發生在哪一行的完整經過也寫進 log
                    logger.debug("工具 " + block["name"] + " 出錯", exc_info=True)

                    tool_result["content"] = "工具執行失敗：" + message
                    # 告訴模型這個結果是錯誤訊息，不是工具正常的結果
                    tool_result["is_error"] = True

                tool_results.append(tool_result)

        conversation.add_tool_results(tool_results)

    for block in reply["content"]:
        if block["type"] == "text":
            return block["text"]


def chat_loop():
    # 這次執行的對話紀錄。程式關掉就沒了
    conversation = Conversation()

    while True:
        question = input("你：")

        # To exit current session
        if question == "/q":
            return

        print("niya：" + ask(conversation, question))
        print(SEPARATOR)
        logger.debug(SEPARATOR)


# 程式的入口：先讀命令列選項、做好啟動設定，再開始聊天
def main():
    parser = argparse.ArgumentParser()
    # action="store_true"：這個選項後面不用接值，有出現就是 True，沒出現就是 False
    parser.add_argument(
        "--debug",
        action="store_true",
        help="把每次送給模型、模型回覆的完整內容寫進 " + LOG_DIR + "/今天的日期.log",
    )
    args = parser.parse_args()

    # 除錯開關：有加 --debug，才把 DEBUG 等級的 log 寫進檔案
    if args.debug:
        # 一天一個檔，例如 logs/2026-11-27.log，跨過半夜會自動換檔
        handler = DailyFileHandler(LOG_DIR)

        logging.basicConfig(
            level=logging.DEBUG,
            # log 交給這個寫手處理，所以會寫進檔案，不再印到終端機
            handlers=[handler],
            # 每一筆 log 的開頭長什麼樣子：時間、等級、哪個檔案記的，然後才是內容
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        print("（除錯紀錄會寫到 " + handler.current_file() + "）")

    chat_loop()


if __name__ == "__main__":
    main()
