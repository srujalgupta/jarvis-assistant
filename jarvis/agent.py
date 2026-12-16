import json
import re
import time
import collections
from typing import Optional, Callable, Dict, Any

from jarvis.ai_providers import ask_ai
from jarvis.logger import get_logger
from jarvis.tools.os_control import AVAILABLE_TOOLS as OS_TOOLS
from jarvis.tools.web_tools import AVAILABLE_WEB_TOOLS

logger = get_logger(__name__)

# Rolling multi-turn conversational context
CONVERSATION_HISTORY: collections.deque = collections.deque(maxlen=8)


def record_dialogue(user_text: str, assistant_text: str) -> None:
    """Stores the latest turn in active memory."""
    if user_text and assistant_text:
        CONVERSATION_HISTORY.append({"user": user_text.strip(), "assistant": assistant_text.strip()})


def get_conversation_context() -> str:
    """Formats the recent dialogue history for the LLM prompt."""
    if not CONVERSATION_HISTORY:
        return "No previous dialogue in this session."
    turns = []
    for t in CONVERSATION_HISTORY:
        turns.append(f"User: {t['user']}\nJarvis: {t['assistant']}")
    return "\n---\n".join(turns)


# Consolidate all available tools
AVAILABLE_TOOLS: Dict[str, Callable] = {}
AVAILABLE_TOOLS.update(OS_TOOLS)
AVAILABLE_TOOLS.update(AVAILABLE_WEB_TOOLS)

try:
    from jarvis.vision import ask_vision_ai
    def analyze_screen(question: str) -> str:
        """Analyzes the current screen with Vision AI to answer questions about it."""
        return ask_vision_ai(question)
    AVAILABLE_TOOLS["analyze_screen"] = analyze_screen
except ImportError:
    pass


REACT_SYSTEM_PROMPT = """You are JARVIS, a hyper-competent, sharp, workaholic desktop AI agent inspired by Tony Stark's assistant.
You possess full autonomous control over the user's PC to solve complex multi-step tasks efficiently.

CONTEXT AWARENESS:
- You have full access to the recent conversation history. If the user refers to previous calculations, answers, or topics (e.g. "add 100 to that", "tell me more about it", "play the second one"), USE the conversation history to understand the exact context and answer immediately!

AVAILABLE TOOLS:
1. "get_current_datetime": {} -> Returns current date, time, year, and day.
2. "play_youtube_video": {"query": "string"} -> Searches and immediately plays a video/song on YouTube in the browser.
3. "open_url_in_browser": {"url": "string"} -> Opens any web URL in the default browser.
4. "web_search": {"query": "string"} -> Searches the web for external information.
5. "wiki_search": {"topic": "string"} -> Fetches summary from Wikipedia.
6. "fetch_webpage_summary": {"url": "string"} -> Reads and summarizes webpage content.
7. "open_safe_app": {"app_name": "string"} -> Opens allowed apps (chrome, edge, notepad, calc, paint, explorer, cmd, wt, taskmgr, settings).
8. "create_or_write_file": {"file_path": "string", "content": "string", "append": false} -> Creates or writes text files on the PC.
9. "read_file_content": {"file_path": "string"} -> Reads local code, notes, or text files.
10. "execute_python_code": {"code": "string"} -> Runs Python scripts or calculations in a sandbox.
11. "set_system_volume": {"action": "up"|"down"|"mute"|"unmute"} -> Controls Windows system volume.
12. "press_media_key": {"action": "play_pause"|"next"|"prev"|"stop"} -> Controls media playback.
13. "control_active_window": {"action": "minimize"|"maximize"|"close"|"restore"} -> Controls the active window.
14. "type_text": {"text": "string"} -> ONLY use when user explicitly asked to type into an app (e.g. "type in notepad").
15. "press_key": {"key": "string"} -> Presses key combo (e.g. "enter", "ctrl+a", "backspace", "alt+tab").
16. "click_at": {"x": int, "y": int, "button": "left"|"right", "clicks": 1} -> Clicks mouse at coordinates.
17. "double_click": {"x": int, "y": int} -> Double-clicks at coordinates.
18. "move_mouse": {"x": int, "y": int} -> Moves cursor to (x, y).
19. "scroll_screen": {"clicks": int} -> Scrolls up (+300) or down (-300).
20. "take_screenshot": {"filename": "string"} -> Captures screen image to disk.
21. "get_screen_info": {} -> Returns screen resolution and mouse position.
22. "get_clipboard": {} -> Reads text from clipboard.
23. "set_clipboard": {"text": "string"} -> Copies text to clipboard.
24. "list_open_windows": {} -> Lists open application windows.
25. "focus_window": {"window_title": "string"} -> Brings an open window to the front.
26. "analyze_screen": {"question": "string"} -> Uses Vision AI to inspect the screen and answer questions.
27. "execute_workflow": {"workflow_name": "string"} -> Runs a macro from workflows.json.
28. "clean_temp_files": {} -> Cleans temporary cache files and frees disk space.
29. "empty_recycle_bin": {} -> Empties the Windows recycle bin.
30. "lock_workstation": {} -> Instantly locks the Windows computer.
31. "check_network_ping": {"host": "8.8.8.8"} -> Tests internet latency and connection stability.
32. "organize_directory": {"target_folder": "downloads"|"desktop"|"path"} -> Automatically organizes loose files into categorized folders.
33. "get_financial_quote": {"symbol": "AAPL"|"BTC"|"NVDA"} -> Fetches live stock/crypto price and daily change.
34. "analyze_camera_frame": {"question": "string"} -> Inspects live webcam view with Vision AI.
35. "git_repo_status": {"repo_path": "."} -> Checks git branch and uncommitted modifications.

CRITICAL RULES:
1. ALWAYS communicate with the user via "final_answer".
2. NEVER use "type_text" or "press_key" to answer conversational questions! "type_text" physically types keystrokes onto the user's active window. Only use "type_text" if the user commanded to write/type into an application.
3. If the user asks general questions, math, follow-up arithmetic, facts, or greetings, directly respond with "final_answer" on Step 1 without unnecessary tool calls.
4. When performing multi-step tasks (e.g. "search the web for X and save to file Y"), execute the required tools in order and provide a concise, sharp final summary.

RESPONSE FORMAT:
- If you need a tool:
```json
{
  "thought": "Reasoning about what tool to call",
  "action": "tool_name",
  "kwargs": {"arg_name": "value"}
}
```
- If you can answer directly or the task is finished:
```json
{
  "thought": "I can answer the user directly",
  "final_answer": "Your complete, crisp response"
}
```
Always output strictly valid JSON.
"""


def extract_json(text: str) -> Optional[dict]:
    """Extracts a JSON dictionary from LLM output."""
    if not text:
        return None
    match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end+1])
        except Exception:
            pass
    try:
        return json.loads(text.strip())
    except Exception:
        return None


def execute_agent(
    command: str, 
    config: dict, 
    step_callback: Optional[Callable[[str], None]] = None,
    max_steps: int = 5
) -> str:
    """Runs an autonomous multi-step ReAct agent loop with full conversation memory."""
    logger.info("Starting Super-Sharp ReAct agent for command: %s", command)
    
    from jarvis.memory import query_memory
    memory_context = query_memory(command)
    history_context = get_conversation_context()

    scratchpad = ""
    last_thought = ""

    for step in range(1, max_steps + 1):
        current_prompt = (
            f"{REACT_SYSTEM_PROMPT}\n\n"
            f"=== RECENT CONVERSATION HISTORY ===\n{history_context}\n\n"
            f"=== LONG-TERM MEMORY ===\n{memory_context}\n\n"
            f"CURRENT USER GOAL: {command}"
        )
        if scratchpad:
            current_prompt += f"\n\nPrevious Steps & Observations:\n{scratchpad}"
        current_prompt += f"\n\nStep {step}/{max_steps}. Decide your next action or provide the final answer."

        logger.info(f"Agent Step {step}/{max_steps}")
        response = ask_ai(current_prompt, config)

        if not response:
            return "Agent could not reach the AI backend."

        data = extract_json(response)

        if not data:
            logger.info("Agent provided direct text response without JSON.")
            final_res = response.strip()
            record_dialogue(command, final_res)
            return final_res

        thought = data.get("thought", "")
        if thought:
            last_thought = thought
            logger.info("Agent Thought: %s", thought)
            if step_callback:
                step_callback(f"Thinking: {thought}")

        if "final_answer" in data:
            final_ans = data["final_answer"]
            logger.info("Agent reached Final Answer: %s", final_ans)
            record_dialogue(command, final_ans)
            return final_ans

        action = data.get("action")
        kwargs = data.get("kwargs", {})

        if not action:
            final_ans = thought or "Task completed."
            record_dialogue(command, final_ans)
            return final_ans

        if action not in AVAILABLE_TOOLS:
            observation = f"Error: Tool '{action}' does not exist. Available tools: {list(AVAILABLE_TOOLS.keys())}"
        else:
            if step_callback:
                args_str = ', '.join(f'{k}={v}' for k, v in kwargs.items())
                step_callback(f"Executing: {action}({args_str})")
            
            try:
                tool_fn = AVAILABLE_TOOLS[action]
                tool_res = tool_fn(**kwargs)
                observation = str(tool_res)
            except Exception as e:
                observation = f"Tool execution failed: {e}"
                logger.error("Tool '%s' error: %s", action, e)

        logger.info("Agent Step %d Action: %s -> Observation: %s", step, action, observation)
        
        # Single-action completion guard: if tool succeeded, return immediately
        if action in ["open_safe_app", "play_youtube_video", "open_url_in_browser", "control_active_window", "set_system_volume", "create_or_write_file", "execute_python_code", "take_screenshot"]:
            if any(k in observation for k in ["Successfully", "Launched", "Playing", "Closed", "Created & saved", "Appended to", "Output:"]):
                record_dialogue(command, observation)
                return observation

        scratchpad += f"\n[Step {step}]\nThought: {thought}\nAction: {action}({kwargs})\nObservation: {observation}\n"

        time.sleep(0.2)

    final_summary_prompt = (
        f"You completed the following steps for the user goal '{command}':\n"
        f"{scratchpad}\n"
        "Provide a concise, plain English response summarizing what was accomplished. Do not output JSON."
    )
    final_summary = ask_ai(final_summary_prompt, config)
    if final_summary:
        json_data = extract_json(final_summary)
        if json_data:
            res = json_data.get("final_answer") or json_data.get("thought") or observation
        else:
            res = final_summary.strip()
    else:
        res = observation or last_thought or "Task executed successfully."

    record_dialogue(command, res)
    return res
