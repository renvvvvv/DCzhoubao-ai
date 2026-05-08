# -*- coding: utf-8 -*-
"""
AI 解析服务 - MiniMax API 接入
"""
import json
import os
from typing import List, Optional
import urllib.request
import urllib.error


def get_ai_config():
    """获取AI配置"""
    return {
        "api_key": os.getenv("AI_API_KEY", ""),
        "api_url": os.getenv("AI_API_URL", ""),
        "model": os.getenv("AI_MODEL", "MiniMax-M2.7"),
    }


def build_prompt(meeting_content: str, unfinished_todos: List[dict]) -> str:
    """构建AI解析Prompt"""
    
    unfinished_text = "\n".join([
        f"{i+1}. [待办ID:{t['id']}] {t['task_name']} - 负责人：{t.get('executor_name', '未分配')}"
        for i, t in enumerate(unfinished_todos)
    ]) if unfinished_todos else "（当前无未完成待办）"
    
    prompt = f"""你是DC运维周例会的智能助手。请根据以下会议纪要，分析每个待办事项的进展，并提取新的待办任务。

## 当前未完成待办列表：
{unfinished_text}

## 会议纪要全文：
{meeting_content}

## 请分析并输出JSON格式结果：
{{
  "updates": [
    {{
      "todo_id": 1,
      "progress_ai": "进展描述（基于会议纪要提取）",
      "status": false,
      "plan_date": "2026-05-05"
    }}
  ],
  "new_todos": [
    {{
      "task_name": "新任务名称",
      "executor_name": "负责人姓名",
      "plan_date": "2026-05-05"
    }}
  ],
  "summary": "会议要点摘要"
}}

注意：
1. updates中的todo_id必须是上面列表中存在的ID
2. 如果某个待办在会议中确认已完成，设置status为true
3. 如果会议中提到了新的任务，添加到new_todos
4. plan_date格式为YYYY-MM-DD，如不确定可留空
5. 输出必须是合法的JSON格式"""
    
    return prompt


def call_minimax_api(prompt: str, api_key: str, api_url: str, model: str) -> Optional[dict]:
    """调用MiniMax API"""
    
    if not api_key or not api_url:
        return None
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你是一个专业的运维会议助手，擅长从会议纪要中提取任务进展和新的待办事项。请严格输出JSON格式。"},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 4096,
    }
    
    try:
        req = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST"
        )
        
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            
            # MiniMax API响应格式处理
            if "choices" in result and len(result["choices"]) > 0:
                content = result["choices"][0].get("message", {}).get("content", "")
                return parse_ai_response(content)
            elif "data" in result:
                # 兼容不同响应格式
                content = result["data"].get("content", "")
                return parse_ai_response(content)
            else:
                return {"error": "Invalid API response format", "raw": result}
                
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8") if e.read() else str(e)
        return {"error": f"API HTTP Error: {e.code}", "detail": error_body}
    except Exception as e:
        return {"error": f"API Call Failed: {str(e)}"}


def parse_ai_response(content: str) -> Optional[dict]:
    """解析AI返回的内容，提取JSON"""
    
    # 尝试直接解析
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass
    
    # 尝试从markdown代码块中提取JSON
    import re
    
    # 匹配 ```json ... ``` 格式
    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except:
            pass
    
    # 匹配纯JSON对象（以{开头，以}结尾）
    json_match = re.search(r'(\{.*\})', content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except:
            pass
    
    # 如果都无法解析，返回原始内容
    return {
        "error": "Failed to parse AI response as JSON",
        "raw_content": content[:1000]
    }


def parse_meeting_with_ai(meeting_content: str, unfinished_todos: List[dict]) -> dict:
    """
    使用AI解析会议纪要
    
    Returns:
        {
            "success": bool,
            "message": str,
            "updates": list,
            "new_todos": list,
            "summary": str
        }
    """
    config = get_ai_config()
    
    if not config["api_key"]:
        return {
            "success": False,
            "message": "AI API Key未配置",
            "updates": [],
            "new_todos": [],
            "summary": ""
        }
    
    prompt = build_prompt(meeting_content, unfinished_todos)
    result = call_minimax_api(prompt, config["api_key"], config["api_url"], config["model"])
    
    if result is None:
        return {
            "success": False,
            "message": "AI API调用失败",
            "updates": [],
            "new_todos": [],
            "summary": ""
        }
    
    if "error" in result:
        return {
            "success": False,
            "message": f"AI解析失败: {result['error']}",
            "updates": [],
            "new_todos": [],
            "summary": result.get("raw_content", "")[:200]
        }
    
    return {
        "success": True,
        "message": "AI解析成功",
        "updates": result.get("updates", []),
        "new_todos": result.get("new_todos", []),
        "summary": result.get("summary", "")
    }

