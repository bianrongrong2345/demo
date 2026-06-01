from flask import Flask, request, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import random
import string
import webbrowser
import threading
import time
import os
import datetime
import requests
import json
from werkzeug.utils import secure_filename

# ZHIPU_API_KEY = os.environ.get('ZHIPU_API_KEY', '')
# 临时测试用：直接填入你的API密钥
ZHIPU_API_KEY = 'bc3ef148cb0749b4911076ec2ba94ab7.sWJyz9wL4XCfHgsz'
ZHIPU_API_URL = 'https://open.bigmodel.cn/api/paas/v4/chat/completions'

def analyze_with_zhipu(content, sender_role, target_role=None, profile=None):
    print(f"[DEBUG] ZHIPU_API_KEY available: {bool(ZHIPU_API_KEY)}")
    print(f"[DEBUG] Content length: {len(content)}")
    print(f"[DEBUG] Sender role: {sender_role}")
    print(f"[DEBUG] Profile: {profile}")
    
    if not ZHIPU_API_KEY:
        print("[DEBUG] No API key, returning None")
        return None
    
    # 构建孩子档案信息
    profile_context = ""
    if profile:
        profile_context = f"""
【孩子档案信息】
- 姓名: {profile.get('name', '未知')}
- 年龄: {profile.get('age', '未知')}岁
- 年级: {profile.get('grade', '未设置')}
- 性格特点: {profile.get('traits', '未设置')}
"""
    
    if sender_role == 'child':
        # 根据年龄和性格调整分析策略
        age_adaptive_guidance = ""
        personality_adaptive_guidance = ""
        
        if profile:
            age = profile.get('age', 0)
            traits = profile.get('traits', [])
            
            # 年龄适应性指导
            if age < 8:
                age_adaptive_guidance = "- 这是一个低龄孩子，语言理解能力有限，需要使用简单易懂的语言和具体的比喻"
            elif age < 12:
                age_adaptive_guidance = "- 这是一个小学阶段的孩子，有一定的理解能力，但仍需要耐心和具体的指导"
            elif age < 15:
                age_adaptive_guidance = "- 这是一个青春期前的孩子，开始有自己的想法，需要给予更多尊重和自主空间"
            else:
                age_adaptive_guidance = "- 这是一个青春期孩子，有较强的自我意识，需要平等对话，避免说教"
            
            # 性格适应性指导
            if any(t in ['敏感内向', '内向害羞', '慢热'] for t in traits):
                personality_adaptive_guidance = "- 根据孩子的敏感内向性格，建议回复要更加温和、共情，给予充分的安全感，避免过于直接或强硬的语气"
            elif any(t in ['活泼好动', '外向开朗', '叛逆好动'] for t in traits):
                personality_adaptive_guidance = "- 根据孩子活泼外向的性格，可以采用更互动、轻松的方式，使用游戏化语言增加参与感"
            elif any(t in ['慢热稳重', '沉稳内敛'] for t in traits):
                personality_adaptive_guidance = "- 根据孩子慢热稳重的性格，回复要有耐心，给孩子足够的思考时间，不要急于求成"
        
        system_prompt = f"""你是一个儿童心理沟通专家，擅长分析孩子发送的消息背后的真实情绪和需求。
当家长收到孩子发来的消息时，你需要帮助家长理解：
1. 孩子的情绪状态（开心、烦躁、沮丧、焦虑等）
2. 孩子真正的需求是什么（被理解、被关注、被尊重、想要自主等）
3. 给出3条适合家长回复的建议，帮助建立更好的亲子沟通

{profile_context}

{age_adaptive_guidance}
{personality_adaptive_guidance}

请以JSON格式返回，包含以下字段：
- emotion: 孩子当前的情绪
- needs: 孩子真正的需求
- suggestions: 3条给家长的建议（每条不超过50字，要结合孩子的年龄和性格特点）

重要：你的分析和建议必须紧密结合孩子的年龄阶段和性格特点，确保回复方式适合这个特定的孩子。"""
        user_prompt = f"孩子说：{content}\n\n请分析这条消息。"
    else:
        # 家长消息优化，根据孩子档案定制
        child_adaptive_guidance = ""
        
        if profile:
            age = profile.get('age', 0)
            traits = profile.get('traits', [])
            child_name = profile.get('name', '孩子')
            
            # 根据孩子年龄调整语气
            if age < 8:
                child_adaptive_guidance = f"- 针对{age}岁低龄孩子，请使用游戏化、比喻式的语言，避免抽象说理\n"
            elif age < 12:
                child_adaptive_guidance = f"- 针对{age}岁小学阶段孩子，请使用鼓励式语言，多给予肯定，适当加入趣味元素\n"
            elif age < 15:
                child_adaptive_guidance = f"- 针对{age}岁青春期前期孩子，请使用平等、合作式表达，避免命令和说教，给予选择权\n"
            else:
                child_adaptive_guidance = f"- 针对{age}岁青春期孩子，请完全尊重、平等对待，像朋友一样沟通，避免家长式的权威语气\n"
            
            # 根据性格调整语气
            if any(t in ['敏感内向', '内向害羞', '慢热'] for t in traits):
                child_adaptive_guidance += f"- 针对敏感内向的孩子，语气要特别温和，先共情再引导，避免给孩子压力\n"
            elif any(t in ['活泼好动', '外向开朗', '叛逆好动'] for t in traits):
                child_adaptive_guidance += f"- 针对活泼好动的孩子，可以采用更互动、轻松的方式，增加趣味性\n"
        
        system_prompt = f"""你是一个亲子沟通优化专家，擅长将家长想要表达的话语转化为更容易被孩子接受的表达方式。
当家长发送消息时，你需要：
1. 分析原消息可能存在的问题（是否太强硬、是否否定孩子、是否缺乏情感等）
2. 提供优化后的表达方式，使其更温和、更尊重孩子、更容易被孩子接受
3. 解释优化理由

{profile_context}

语气和表达方式适配：
{child_adaptive_guidance if child_adaptive_guidance else "- 请根据孩子的特点调整语气和表达方式"}

请以JSON格式返回，包含以下字段：
- issues: 原消息可能存在的1-2个问题
- adjusted: 优化后的表达（要特别适合这个孩子的年龄和性格）
- reason: 优化理由

重要：优化后的表达必须完全适配孩子的年龄阶段和性格特点！"""
        user_prompt = f"家长想对孩子说：{content}\n\n请优化这条消息，使其更适合说给孩子听。"
    
    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ]
        }
        print(f"[DEBUG] Making request to: {ZHIPU_API_URL}")
        print(f"[DEBUG] Request data: {data}")
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=30)
        print(f"[DEBUG] Response status: {response.status_code}")
        print(f"[DEBUG] Response content: {response.text[:200]}...")
        
        if response.status_code == 200:
            result = response.json()
            ai_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            print(f"[DEBUG] AI content received: {ai_content[:100]}...")
            
            # 清理markdown代码块
            if ai_content and '```json' in ai_content:
                ai_content = ai_content.split('```json')[1]
                if '```' in ai_content:
                    ai_content = ai_content.split('```')[0]
            elif ai_content and '```' in ai_content:
                ai_content = ai_content.split('```')[1]
            
            ai_content = ai_content.strip()
            print(f"[DEBUG] Cleaned AI content: {ai_content[:100]}...")
            return ai_content
        else:
            print(f"[DEBUG] API error: {response.text}")
            return None
    except Exception as e:
        print(f"[DEBUG] Zhipu API exception: {e}")
        import traceback
        print(f"[DEBUG] Traceback: {traceback.format_exc()}")
        return None

basedir = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'family.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'ai-family-education-secret')
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'uploads')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
CORS(app)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    nickname = db.Column(db.String(80))
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    avatar = db.Column(db.String(200))
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'nickname': self.nickname,
            'role': self.role,
            'family_id': self.family_id,
            'avatar': self.avatar
        }

class Family(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    invite_code = db.Column(db.String(6), unique=True, nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'invite_code': self.invite_code,
            'admin_id': self.admin_id
        }

class FamilyRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'family_id': self.family_id,
            'status': self.status
        }

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())
    ai_analysis = db.Column(db.Text)
    
    def to_dict(self):
        sender = User.query.get(self.sender_id)
        receiver = User.query.get(self.receiver_id)
        return {
            'id': self.id,
            'sender_id': self.sender_id,
            'sender_name': sender.nickname or sender.username,
            'sender_role': sender.role,
            'sender_avatar': sender.avatar,
            'receiver_id': self.receiver_id,
            'receiver_name': receiver.nickname or receiver.username,
            'content': self.content,
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'ai_analysis': self.ai_analysis
        }

class StudyPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    goal = db.Column(db.Text, nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    age_group = db.Column(db.String(20), nullable=False)
    daily_time = db.Column(db.String(20), nullable=False)
    summary = db.Column(db.Text)
    weekly_plan = db.Column(db.Text)
    daily_plan = db.Column(db.Text)
    tips = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        return {
            'id': self.id,
            'goal': self.goal,
            'duration': self.duration,
            'age_group': self.age_group,
            'daily_time': self.daily_time,
            'summary': self.summary,
            'weekly_plan': self.weekly_plan,
            'daily_plan': self.daily_plan,
            'tips': self.tips,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }

class GrowthLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    content = db.Column(db.Text, nullable=False)
    tags = db.Column(db.Text)
    ai_analysis = db.Column(db.Text)
    like_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.datetime.now())
    
    def to_dict(self):
        user = User.query.get(self.user_id)
        # 确保时间是本地时间（处理时区问题）
        created_at = self.created_at
        if created_at:
            # 添加时区信息，让前端能正确解析
            created_at_str = created_at.strftime('%Y-%m-%d %H:%M:%S')
        else:
            created_at_str = ''
        return {
            'id': self.id,
            'content': self.content,
            'tags': self.tags.split(',') if self.tags else [],
            'ai_analysis': self.ai_analysis,
            'like_count': self.like_count,
            'liked': False,
            'author_name': user.nickname or user.username,
            'created_at': created_at_str
        }

class GrowthSummary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    summary_content = db.Column(db.Text)
    suggestions_content = db.Column(db.Text)
    activity_data = db.Column(db.Text)
    generated_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    related_logs_count = db.Column(db.Integer, default=0)
    
    def to_dict(self):
        return {
            'summary_content': self.summary_content,
            'suggestions_content': self.suggestions_content,
            'activity_data': json.loads(self.activity_data) if self.activity_data else [0,0,0,0,0,0,0],
            'generated_at': self.generated_at.strftime('%Y-%m-%d %H:%M') if self.generated_at else None,
            'related_logs_count': self.related_logs_count
        }

class ChildDiary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    content = db.Column(db.Text, nullable=False)
    mood = db.Column(db.String(20), default='一般')
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        return {
            'id': self.id,
            'content': self.content,
            'mood': self.mood,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class ChildCheckin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date = db.Column(db.Date, nullable=False)
    task_id = db.Column(db.Integer)
    completed = db.Column(db.Boolean, default=False)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'date', 'task_id', name='unique_checkin'),)

class CommunityCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    icon = db.Column(db.String(20), default='📝')
    post_count = db.Column(db.Integer, default=0)

class CommunityPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default='经验分享')
    is_anonymous = db.Column(db.Boolean, default=False)
    is_hot = db.Column(db.Boolean, default=False)
    view_count = db.Column(db.Integer, default=0)
    like_count = db.Column(db.Integer, default=0)
    comment_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self, user=None):
        user_obj = User.query.get(self.user_id) if self.user_id else None
        return {
            'id': self.id,
            'user_id': self.user_id,
            'username': user_obj.username if user_obj else '未知',
            'nickname': '匿名用户' if self.is_anonymous else (user_obj.nickname if user_obj and user_obj.nickname else user_obj.username if user_obj else '未知'),
            'title': self.title,
            'content': self.content,
            'category': self.category,
            'is_anonymous': self.is_anonymous,
            'is_hot': self.is_hot,
            'view_count': self.view_count,
            'like_count': self.like_count,
            'comment_count': self.comment_count,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
            'is_liked': False,
            'is_collected': False
        }

class CommunityComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('community_post.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    content = db.Column(db.Text, nullable=False)
    is_anonymous = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        user_obj = User.query.get(self.user_id) if self.user_id else None
        return {
            'id': self.id,
            'post_id': self.post_id,
            'user_id': self.user_id,
            'username': user_obj.username if user_obj else '未知',
            'nickname': '匿名用户' if self.is_anonymous else (user_obj.nickname if user_obj and user_obj.nickname else user_obj.username if user_obj else '未知'),
            'content': self.content,
            'is_anonymous': self.is_anonymous,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class CommunityLike(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('community_post.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    __table_args__ = (db.UniqueConstraint('post_id', 'user_id', name='unique_like'),)

class CommunityCollection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('community_post.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    __table_args__ = (db.UniqueConstraint('post_id', 'user_id', name='unique_collect'),)

class FamilyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    assignee_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    due_date = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    completed_at = db.Column(db.DateTime)
    
    def to_dict(self):
              assignee = User.query.get(self.assignee_id) if self.assignee_id else None
              assignee_name = '未分配'
              if assignee:
                  if assignee.nickname:
                      assignee_name = assignee.nickname
                  elif assignee.username:
                      assignee_name = assignee.username
                  elif assignee.role:
                      role_map = {'father': '爸爸', 'mother': '妈妈', 'child': '孩子', 'grandfather': '爷爷', 'grandmother': '奶奶'}
                      assignee_name = role_map.get(assignee.role, assignee.role)
              return {
                  'id': self.id,
                  'family_id': self.family_id,
                  'title': self.title,
                  'description': self.description,
                  'assignee_id': self.assignee_id,
                  'assignee_name': assignee_name,
                  'due_date': self.due_date.strftime('%Y-%m-%d %H:%M') if self.due_date else '',
                  'status': self.status,
                  'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
                  'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M') if self.completed_at else ''
              }

class FamilyCalendar(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    location = db.Column(db.String(200))
    event_type = db.Column(db.String(50), default='其他')
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        return {
            'id': self.id,
            'family_id': self.family_id,
            'title': self.title,
            'description': self.description,
            'start_time': self.start_time.strftime('%Y-%m-%d %H:%M') if self.start_time else '',
            'end_time': self.end_time.strftime('%Y-%m-%d %H:%M') if self.end_time else '',
            'location': self.location,
            'event_type': self.event_type,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class FamilyShopping(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    item_name = db.Column(db.String(200), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    unit = db.Column(db.String(50), default='个')
    category = db.Column(db.String(50), default='其他')
    status = db.Column(db.String(20), default='pending')
    added_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    bought_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    bought_at = db.Column(db.DateTime)
    
    def to_dict(self):
        added_by = User.query.get(self.added_by_id) if self.added_by_id else None
        bought_by = User.query.get(self.bought_by_id) if self.bought_by_id else None
        return {
            'id': self.id,
            'family_id': self.family_id,
            'item_name': self.item_name,
            'quantity': self.quantity,
            'unit': self.unit,
            'category': self.category,
            'status': self.status,
            'added_by_name': added_by.nickname if added_by else '未知',
            'bought_by_name': bought_by.nickname if bought_by else '',
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
            'bought_at': self.bought_at.strftime('%Y-%m-%d %H:%M') if self.bought_at else ''
        }

class ChildHealth(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    child_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    record_type = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text)
    record_date = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        child = User.query.get(self.child_id) if self.child_id else None
        return {
            'id': self.id,
            'family_id': self.family_id,
            'child_id': self.child_id,
            'child_name': child.nickname if child else '',
            'record_type': self.record_type,
            'content': self.content,
            'record_date': self.record_date.strftime('%Y-%m-%d') if self.record_date else '',
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class FamilyNotice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'))
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        author = User.query.get(self.author_id) if self.author_id else None
        return {
            'id': self.id,
            'family_id': self.family_id,
            'title': self.title,
            'content': self.content,
            'author_id': self.author_id,
            'author_name': author.nickname if author else '',
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class FamilyGroupMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    message_type = db.Column(db.String(20), default='text')
    ai_emotion = db.Column(db.String(50))
    ai_emotion_score = db.Column(db.Float)
    ai_suggestions = db.Column(db.Text)
    ai_growth_moment = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        sender = User.query.get(self.sender_id) if self.sender_id else None
        return {
            'id': self.id,
            'family_id': self.family_id,
            'sender_id': self.sender_id,
            'sender_name': sender.nickname if sender and sender.nickname else (sender.username if sender else '未知'),
            'sender_role': sender.role if sender else '',
            'sender_avatar': sender.avatar if sender else '',
            'content': self.content,
            'message_type': self.message_type,
            'ai_emotion': self.ai_emotion,
            'ai_emotion_score': self.ai_emotion_score,
            'ai_growth_moment': self.ai_growth_moment,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class FamilyChatSummary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'), nullable=False)
    summary_type = db.Column(db.String(20), default='daily')
    summary_content = db.Column(db.Text)
    emotion_stats = db.Column(db.Text)
    message_count = db.Column(db.Integer, default=0)
    generated_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        return {
            'id': self.id,
            'family_id': self.family_id,
            'summary_type': self.summary_type,
            'summary_content': self.summary_content,
            'emotion_stats': json.loads(self.emotion_stats) if self.emotion_stats else {},
            'message_count': self.message_count,
            'generated_at': self.generated_at.strftime('%Y-%m-%d %H:%M') if self.generated_at else ''
        }

class GrowthMoment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    source_message_id = db.Column(db.Integer, db.ForeignKey('family_group_message.id'))
    content = db.Column(db.Text, nullable=False)
    moment_type = db.Column(db.String(50))
    synced_to_diary = db.Column(db.Boolean, default=False)
    diary_log_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def to_dict(self):
        user = User.query.get(self.user_id) if self.user_id else None
        return {
            'id': self.id,
            'family_id': self.family_id,
            'user_id': self.user_id,
            'user_name': user.nickname if user and user.nickname else (user.username if user else '未知'),
            'source_message_id': self.source_message_id,
            'content': self.content,
            'moment_type': self.moment_type,
            'synced_to_diary': self.synced_to_diary,
            'diary_log_id': self.diary_log_id,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

class ChildProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    personality_tags = db.Column(db.Text)
    grade = db.Column(db.String(50))
    interests = db.Column(db.Text)
    is_pinned = db.Column(db.Boolean, default=False)
    is_archived = db.Column(db.Boolean, default=False)
    sort_order = db.Column(db.Integer, default=0)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def calculate_age(self):
        today = datetime.datetime.now().date()
        birth = self.birth_date
        age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        return age
    
    def get_age_group(self):
        age = self.calculate_age()
        if age < 3:
            return '学龄前（0-2岁）'
        elif age <= 5:
            return '学龄前（3-5岁）'
        elif age <= 8:
            return '小学低年级（1-3年级）'
        elif age <= 11:
            return '小学高年级（4-6年级）'
        elif age <= 14:
            return '初中（7-9年级）'
        else:
            return '高中及以上'
    
    def to_dict(self):
        creator = User.query.get(self.created_by) if self.created_by else None
        return {
            'id': self.id,
            'family_id': self.family_id,
            'name': self.name,
            'gender': self.gender,
            'birth_date': self.birth_date.strftime('%Y-%m-%d'),
            'age': self.calculate_age(),
            'age_group': self.get_age_group(),
            'personality_tags': self.personality_tags.split(',') if self.personality_tags else [],
            'grade': self.grade,
            'interests': self.interests.split(',') if self.interests else [],
            'is_pinned': self.is_pinned,
            'is_archived': self.is_archived,
            'sort_order': self.sort_order,
            'created_by': self.created_by,
            'creator_name': creator.nickname if creator and creator.nickname else (creator.username if creator else ''),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M') if self.updated_at else ''
        }

class KnowledgeBase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    keywords = db.Column(db.Text)
    content = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'category': self.category,
            'keywords': self.keywords.split(',') if self.keywords else [],
            'content': self.content,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M') if self.updated_at else ''
        }

def init_knowledge_base():
    db.session.query(KnowledgeBase).delete()
    
    contents = [
            KnowledgeBase(category='安全常识', title='儿童居家安全注意事项', keywords='儿童安全,居家安全,防跌落,防触电,防误食,窗户安全,插座保护', content='儿童居家安全是每位家长必须关注的重要课题。以下是关键的注意事项：\n\n【防跌落】\n1. 窗户安装防护栏，确保间隙不超过10厘米\n2. 阳台高度不足1.1米需加装防护网\n3. 避免在窗边放置可攀爬的家具\n4. 楼梯口安装儿童安全门\n\n【防触电】\n1. 所有插座安装安全保护盖\n2. 使用儿童安全插座（带保护门）\n3. 电线应收纳到儿童触及不到的地方\n4. 大功率电器不用时拔掉插头\n\n【防误食】\n1. 药品、清洁剂等放在高处或锁柜中\n2. 小零件、硬币等放到儿童够不到的地方\n3. 定期检查玩具是否有松动的小零件\n4. 食品安全：避免给幼儿食用坚果、果冻等易噎食物\n\n【其他安全】\n1. 家具边角安装防撞条\n2. 浴室防滑垫和恒温龙头\n3. 厨房门安装儿童锁\n4. 锐利刀具放置在高处'),
            
            KnowledgeBase(category='安全常识', title='儿童防溺水安全常识', keywords='防溺水,游泳安全,水池安全,急救知识,儿童安全,溺水预防', content='溺水是儿童意外伤害的主要原因之一，预防和急救知识至关重要：\n\n【预防措施】\n1. 幼儿洗澡时全程看护，绝不离开\n2. 游泳池、浴缸使用后立即排空\n3. 家中蓄水容器加盖或放置到儿童触及不到的地方\n4. 游泳时穿合格的救生设备\n5. 教导儿童不擅自接近水边\n\n【年龄分段建议】\n- 0-4岁：全程看护，浴缸、洗手间都要注意\n- 5-12岁：教授游泳技能，但任何水体活动都需成人陪同\n- 13岁以上：仍需强调安全意识，避免单独野泳\n\n【识别溺水】\n- 溺水儿童不会大声呼救\n- 可能表现：嘴巴在水下、手臂拍水、身体垂直等\n\n【紧急救援】\n1. 立即呼救并拨打120\n2. 安全救援：使用长杆、浮具等\n3. 脱离水面后检查呼吸\n4. 无呼吸立即进行心肺复苏\n5. 即使孩子看起来没事，也要送医检查'),
            
            KnowledgeBase(category='安全常识', title='儿童交通安全教育要点', keywords='交通安全,过马路,乘车安全,儿童安全,骑行安全,校车安全', content='交通安全是儿童安全教育的重要组成部分：\n\n【步行安全】\n1. 教导"停、看、听"原则\n2. 使用人行道和过街设施\n3. 夜间穿反光衣物\n4. 不在马路上玩耍\n\n【乘车安全】\n1. 正确使用安全座椅（按年龄、体重选择）\n2. 12岁以下儿童坐在后座\n3. 不将儿童独自留在车内\n4. 车门儿童锁的使用\n\n【骑行安全】\n1. 骑自行车、平衡车佩戴头盔\n2. 不在机动车道骑行\n3. 遵守交通信号灯\n4. 注意车辆盲区\n\n【校车安全】\n1. 在指定地点等候\n2. 上车后系好安全带\n3. 不将头手伸出窗外\n4. 下车后注意过往车辆'),
            
            KnowledgeBase(category='安全常识', title='儿童防拐骗安全知识', keywords='防拐骗,儿童安全,陌生人,自我保护,安全教育', content='保护儿童免受拐骗需要家长和孩子共同努力：\n\n【家长防护措施】\n1. 不让幼童离开视线范围\n2. 选择正规托幼机构\n3. 教会孩子记住家庭信息（姓名、电话、地址）\n4. 使用可追踪的儿童定位设备\n5. 与孩子约定接送暗语\n\n【儿童自我保护】\n1. 不轻信陌生人，不接受礼物和邀请\n2. 不独自与陌生人接触\n3. 遇到危险大声呼救\n4. 记住"不给、不听、不跟"原则\n5. 遇到危险往人多的地方跑\n\n【识别危险信号】\n1. 陌生人请求帮助（带路、找人等）\n2. 假冒熟人接近\n3. 强行拖拽\n4. 伪装成工作人员\n\n【紧急应对】\n1. 大声呼喊"我不认识他"\n2. 破坏周围物品引起注意\n3. 记住"赖地不起"技巧\n4. 立即向警察或保安求助'),
            
            KnowledgeBase(category='安全常识', title='儿童用火用电安全常识', keywords='用火安全,用电安全,防火,防触电,儿童安全,家庭安全', content='火和电是家庭中潜在的危险因素：\n\n【用火安全】\n1. 打火机、火柴放在儿童触及不到的地方\n2. 厨房做饭时不让幼儿进入\n3. 教导儿童不玩火柴、打火机\n4. 了解家中灭火器位置\n5. 制定家庭火灾逃生计划\n\n【用电安全】\n1. 插座、电线远离儿童\n2. 不湿手触摸电器\n3. 雷雨天避免使用电器\n4. 电器不用时拔掉插头\n5. 定期检查电线是否老化\n\n【火灾逃生】\n1. 弯腰低姿逃离\n2. 用湿毛巾捂住口鼻\n3. 不乘坐电梯\n4. 到达安全地带后拨打119\n5. 家庭定期演练逃生路线'),
            
            KnowledgeBase(category='亲子游戏', title='室内亲子互动小游戏推荐', keywords='亲子游戏,室内游戏,互动游戏,亲子活动,不用道具,趣味游戏', content='无需复杂道具，利用家中物品即可开展有趣的亲子游戏：\n\n【手指游戏】\n1. 手指谣：边念儿歌边做动作\n2. 猜手指：在背后放东西让孩子猜\n3. 手指画：用手指蘸颜料作画\n\n【语言游戏】\n1. 故事接龙：每人讲一句组成故事\n2. 猜谜语：简单有趣的谜语竞猜\n3. 描述猜物：描述物品特征让孩子猜\n\n【动作游戏】\n1. 模仿秀：模仿动物、人物的动作\n2. 123木头人：经典规则游戏\n3. 亲子瑜伽：简单的亲子瑜伽动作\n\n【创意游戏】\n1. 积木搭建：发挥想象力建造各种造型\n2. 纸箱创意：把纸箱变成城堡、飞船等\n3. 家庭表演：分角色表演故事\n\n【互动好处】\n- 增进亲子感情\n- 促进语言发展\n- 锻炼动手能力\n- 培养专注力'),
            
            KnowledgeBase(category='亲子游戏', title='低龄儿童专注力训练游戏', keywords='专注力,注意力,训练游戏,3-6岁,学龄前,儿童发展', content='专注力是学习能力的基础，以下游戏有助于培养：\n\n【视觉专注】\n1. 找不同：两幅相似图片找差异\n2. 舒尔特表格：按顺序指出数字\n3. 迷宫游戏：从起点走到终点\n\n【听觉专注】\n1. 数数游戏：听到特定字拍手\n2. 复述故事：听完复述关键情节\n3. 声音辨别：猜猜是什么声音\n\n【动作专注】\n1. 穿珠子：锻炼手眼协调\n2. 拼图游戏：从简单到复杂\n3. 堆积木：保持平衡搭建\n\n【游戏技巧】\n1. 从5分钟开始，逐渐延长\n2. 游戏难度要适中\n3. 给予正向鼓励\n4. 创造安静无干扰的环境\n5. 一次只玩一个游戏\n\n【注意事项】\n- 不同年龄专注时长不同（3岁约6分钟，6岁约15分钟）\n- 允许适度分心，不要过度干预\n- 保持游戏趣味性'),
            
            KnowledgeBase(category='亲子游戏', title='多孩家庭友好亲子游戏', keywords='多孩家庭,兄弟姐妹,亲子游戏,互动游戏,家庭活动,合作游戏', content='多孩家庭的游戏需要兼顾每个孩子的特点和需求：\n\n【合作类游戏】\n1. 接力拼图：多人分工完成大拼图\n2. 家庭球队：分组进行球类活动\n3. 合作搭建：用积木合作建房子\n\n【竞争类游戏】\n1. 棋类游戏：飞行棋、象棋等\n2. 问答比赛：知识竞答\n3. 运动比赛：拍球、跳绳比赛\n\n【角色扮演】\n1. 家庭剧场：分角色表演\n2. 商店游戏：模拟购物\n3. 医生游戏：照顾生病的孩子\n\n【年龄差异应对】\n1. 大孩子当小助手或裁判\n2. 设置不同难度级别\n3. 强调互助而非竞争\n4. 单独与每个孩子相处的时间\n\n【引导技巧】\n- 公平对待，不比较\n- 鼓励大的帮助小的\n- 制定轮流规则\n- 强调团队精神'),
            
            KnowledgeBase(category='亲子游戏', title='促进亲子沟通的互动游戏', keywords='亲子沟通,情感交流,互动游戏,家庭教育,心灵沟通', content='通过游戏打开亲子沟通的大门：\n\n【情感表达类】\n1. 心情脸谱：画出今天的心情\n2. 拥抱时光：每天固定拥抱时间\n3. 优点大轰炸：互相说优点\n\n【分享类游戏】\n1. 今日三件事：分享今天开心/困难/期待的事\n2. 秘密盒子：写下小秘密放入\n3. 家庭会议：每周固定时间交流\n\n【理解类游戏】\n1. 角色互换：体验对方的角色\n2. 猜猜在想什么：猜对方的心思\n3. 换位思考：讨论不同观点\n\n【深度对话】\n1. 如果可以...：想象类问题\n2. 童年回忆：分享小时候的故事\n3. 未来梦想：聊聊长大想做什么\n\n【沟通技巧】\n- 放下手机，全心倾听\n- 不打断，不评判\n- 接纳孩子的情绪\n- 用开放式问题引导'),
            
            KnowledgeBase(category='亲子旅游', title='低龄儿童短途亲子游方案', keywords='亲子游,亲子旅游,短途游,0-3岁,婴幼儿,周末游,亲子出行', content='带小宝宝出行需要更多准备，以下是实用建议：\n\n【目的地选择】\n1. 车程2小时以内\n2. 设施完善的亲子景点\n3. 避免人多拥挤的地方\n4. 有母婴室的场所\n\n【行程安排】\n1. 时间灵活，不赶路\n2. 留出充足休息时间\n3. 准备孩子喜欢的零食和玩具\n4. 午睡时间合理安排\n\n【必备物品】\n1. 尿布、湿巾、换洗衣物\n2. 常用药品（退烧药、创可贴）\n3. 婴儿背带或轻便推车\n4. 保温水壶和餐具\n5. 安抚物品（玩具、毛绒）\n\n【安全注意】\n1. 车辆安装安全座椅\n2. 防止走失，使用防走失包\n3. 注意饮食卫生\n4. 防晒防蚊措施'),
            
            KnowledgeBase(category='亲子旅游', title='低成本周末亲子游路线', keywords='低成本,周末游,亲子游,亲子旅游,经济实惠,免费景点,亲子活动', content='不用花大钱也能享受美好的亲子时光：\n\n【免费或低价去处】\n1. 公园：野餐、踢球、放风筝\n2. 图书馆：亲子阅读时光\n3. 博物馆：很多免费开放的博物馆\n4. 郊外：爬山、郊游、农家乐\n\n【创意玩法】\n1. 城市探索：按图索骥发现城市角落\n2. 主题寻宝：在家附近进行寻宝游戏\n3. 露营体验：近郊露营，亲近自然\n4. 亲子烘焙：在家一起做美食\n\n【预算规划】\n1. 提前规划，避免临时决定\n2. 利用团购和优惠\n3. 自带食物和水\n4. 选择淡季出行\n\n【注意事项】\n- 体验比花费更重要\n- 孩子的快乐不在于花钱多少\n- 充分的准备让旅途更顺利\n- 安全第一，选择适合孩子年龄的活动'),
            
            KnowledgeBase(category='亲子旅游', title='亲子游出行准备清单', keywords='出行准备,行李清单,亲子游,亲子旅游,旅游必备,清单 checklist', content='完善的准备是愉快旅途的保障：\n\n【证件类】\n1. 身份证/户口本\n2. 医保卡\n3. 旅行保险\n\n【衣物类】\n1. 根据天气准备衣物\n2. 备换衣服多带1-2套\n3. 舒适的鞋子\n4. 帽子、防晒衣\n\n【饮食类】\n1. 奶瓶、保温杯\n2. 零食（健康小食）\n3. 常用餐具\n4. 保温袋（保存食物）\n\n【护理类】\n1. 防晒霜SPF50+\n2. 驱蚊产品\n3. 纸巾、湿巾\n4. 常用药品\n5. 创可贴\n\n【娱乐类】\n1. 孩子喜欢的玩具/绘本\n2. 平板电脑（下载好内容）\n3. 画笔和纸\n\n【安全类】\n1. 防走失措施\n2. 紧急联系方式卡片\n3. 儿童推车/背带'),
            
            KnowledgeBase(category='亲子旅游', title='自然教育类亲子游攻略', keywords='自然教育,亲子游,亲子旅游,户外探索,自然科学,自然观察,教育旅游', content='在自然中学习和成长：\n\n【活动类型】\n1. 森林探险：认识植物、观察动物\n2. 农田体验：采摘、种植、认识农作物\n3. 地质探索：观察岩石、化石、矿物\n4. 天文观测：观星、认识星座\n\n【教育目标】\n1. 培养观察力\n2. 激发好奇心\n3. 增强环保意识\n4. 促进身心健康\n\n【实用建议】\n1. 带上放大镜、望远镜等工具\n2. 准备自然观察记录本\n3. 穿着适合户外活动的衣物\n4. 注意天气变化\n5. 尊重自然，不破坏环境\n\n【年龄适配】\n- 0-3岁：以感官体验为主\n- 3-6岁：简单的观察和描述\n- 6岁以上：深入探索和记录\n\n【安全注意】\n- 了解当地环境特点\n- 防范蚊虫和野生动物\n- 带上急救用品'),
            
            KnowledgeBase(category='亲子沟通', title='亲子沟通实用技巧', keywords='亲子沟通,沟通技巧,家庭教育,亲子关系,有效沟通', content='良好的亲子沟通是建立亲密关系的基础：\n\n【基本原则】\n1. 平等尊重：把孩子当作独立的个体\n2. 积极倾听：不打断，理解孩子的感受\n3. 真诚表达：用温和的语言表达期望\n4. 接纳情绪：允许孩子表达负面情绪\n\n【沟通技巧】\n1. 用"我"开头："我担心"而非"你总是"\n2. 具体表扬：表扬努力而非聪明\n3. 选择时机：避免在情绪激动时沟通\n4. 非语言沟通：眼神、肢体、语气同样重要\n\n【常见场景】\n- 孩子不愿分享时：理解并给予时间\n- 孩子发脾气时：先接纳情绪再解决问题\n- 孩子做错事时：关注行为而非人格\n- 青春期叛逆：给予空间，保持渠道畅通\n\n【每日练习】\n1. 固定的聊天时间\n2. 分享一天中最开心/困难的事\n3. 睡前故事时光\n4. 周末家庭活动'),
            
            KnowledgeBase(category='亲子沟通', title='如何和孩子聊负面话题', keywords='负面话题,敏感话题,死亡教育,性教育,心理沟通,亲子对话', content='孩子会面临各种负面话题，如何有效沟通：\n\n【死亡教育】\n1. 根据孩子年龄用简单语言解释\n2. 不美化也不丑化\n3. 允许孩子表达悲伤\n4. 用绘本、故事辅助理解\n\n【分离/离婚】\n1. 诚实地解释家庭变化\n2. 强调父母的爱不变\n3. 不在孩子面前指责对方\n4. 关注孩子的情绪变化\n\n【校园欺凌】\n1. 倾听孩子的描述，不打断\n2. 肯定孩子说出问题的勇气\n3. 与学校保持沟通\n4. 必要时寻求专业帮助\n\n【性教育话题】\n1. 坦然面对，不回避\n2. 使用正确名称\n3. 适时适度的教育\n4. 建立安全意识\n\n【沟通原则】\n- 诚实但温和\n- 接纳孩子的情绪\n- 适时寻求专业帮助\n- 保持渠道畅通'),
            
            KnowledgeBase(category='亲子沟通', title='多孩家庭沟通注意事项', keywords='多孩家庭,兄弟姐妹,公平对待,家庭教育,沟通技巧', content='多孩家庭需要平衡每个孩子的需求：\n\n【公平原则】\n1. 时间公平：单独相处的时间\n2. 关注公平：每个孩子的特别时刻\n3. 规则公平：同样的行为标准\n\n【避免比较】\n1. 不在孩子间比较\n2. 尊重每个孩子的特点\n3. 认可个体差异\n4. 鼓励合作而非竞争\n\n【冲突处理】\n1. 先听每个孩子的说法\n2. 不急着评判\n3. 引导孩子自己解决问题\n4. 制定轮流规则\n\n【培养感情】\n1. 鼓励互相帮助\n2. 创造合作游戏的机会\n3. 单独相处的时间\n4. 家庭仪式感\n\n【父母心态】\n- 每个孩子都是独特的\n- 公平不等于完全相同\n- 给予每个孩子专属的爱\n- 接受孩子间的差异'),
            
            KnowledgeBase(category='学习辅导', title='高效作业辅导技巧', keywords='作业辅导,高效学习,学习方法,时间管理,亲子辅导,学习习惯', content='帮助孩子高效完成作业的实用技巧：\n\n【环境准备】\n1. 创造安静整洁的学习环境\n2. 准备好所需的学习用品\n3. 确保充足的光线和舒适的坐姿\n\n【时间管理】\n1. 制定作业计划，按科目排序\n2. 番茄工作法：专注25分钟休息5分钟\n3. 优先完成困难科目\n\n【辅导技巧】\n1. 引导式提问，培养独立思考\n2. 先理解题目再解答\n3. 检查作业时注重方法而非答案\n4. 记录错题，定期复习\n\n【家长心态】\n- 保持耐心，避免急躁\n- 鼓励为主，减少批评\n- 培养孩子自主学习能力\n- 合理安排休息和娱乐时间'),
            
            KnowledgeBase(category='学习辅导', title='儿童时间管理指南', keywords='时间管理,儿童习惯,学习计划,效率提升,时间规划,自律培养', content='帮助孩子建立良好时间管理习惯：\n\n【时间认知】\n1. 认识时钟和时间单位\n2. 制作可视化时间表\n3. 区分重要和紧急的事\n\n【日常规划】\n1. 制定固定的作息时间表\n2. 学习任务按优先级排序\n3. 预留弹性时间应对突发\n\n【工具推荐】\n1. 计时器或闹钟提醒\n2. 任务清单和打卡表\n3. 日历标记重要事项\n\n【培养策略】\n1. 从简单的时间管理开始\n2. 给予适当的自主权\n3. 及时表扬和鼓励\n4. 家长以身作则')]
    
    for content in contents:
        db.session.add(content)
    db.session.commit()
    print(f"[Knowledge Base] Initialized {len(contents)} knowledge base contents")

def generate_invite_code():
    return ''.join(random.choices(string.digits, k=6))

@app.route('/')
def index():
    return app.send_static_file('index.html')

@app.route('/<path:filename>')
def serve_static(filename):
    return app.send_static_file(filename)

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    role = data.get('role')
    invite_code = data.get('invite_code', '').strip()
    child_age = data.get('child_age')
    
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    
    if not role:
        return jsonify({'success': False, 'message': '请选择身份角色'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已存在'}), 400
    
    if invite_code:
        family = Family.query.filter_by(invite_code=invite_code).first()
        if not family:
            return jsonify({'success': False, 'message': '邀请码无效，请检查后重试'}), 400
        
        user = User(username=username, password=password, role=role)
        db.session.add(user)
        db.session.commit()
        
        request_exists = FamilyRequest.query.filter_by(user_id=user.id, family_id=family.id).first()
        if request_exists:
            return jsonify({'success': False, 'message': '您已提交过加入申请，请等待审核'}), 400
        
        family_request = FamilyRequest(user_id=user.id, family_id=family.id)
        db.session.add(family_request)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '申请已提交，请等待家庭管理员审核',
            'user': user.to_dict()
        })
    else:
        new_invite_code = generate_invite_code()
        while Family.query.filter_by(invite_code=new_invite_code).first():
            new_invite_code = generate_invite_code()
        
        user = User(username=username, password=password, role=role)
        db.session.add(user)
        db.session.commit()
        
        family = Family(name=f"{username}的家庭", invite_code=new_invite_code, admin_id=user.id)
        db.session.add(family)
        db.session.commit()
        
        user.family_id = family.id
        db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '注册成功',
        'user': user.to_dict(),
        'family': family.to_dict()
    })

@app.route('/api/family/join', methods=['POST'])
def join_family():
    data = request.get_json()
    username = data.get('username')
    invite_code = data.get('invite_code')
    
    if not username or not invite_code:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 400
    
    family = Family.query.filter_by(invite_code=invite_code).first()
    if not family:
        return jsonify({'success': False, 'message': '邀请码无效'}), 400
    
    if user.family_id == family.id:
        return jsonify({'success': False, 'message': '您已在该家庭中'}), 400
    
    if user.family_id == family.id:
        return jsonify({'success': False, 'message': '您已在该家庭中'}), 400
    
    request_exists = FamilyRequest.query.filter_by(user_id=user.id, family_id=family.id, status='pending').first()
    if request_exists:
        return jsonify({'success': False, 'message': '您已提交过加入申请，请等待审核'}), 400
    
    family_request = FamilyRequest(user_id=user.id, family_id=family.id)
    db.session.add(family_request)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '申请已提交，请等待家庭管理员审核',
        'family': family.to_dict()
    })

@app.route('/api/family/requests', methods=['GET'])
def get_family_requests():
    family_id = request.args.get('family_id')
    if not family_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    requests = FamilyRequest.query.filter_by(family_id=family_id, status='pending').all()
    result = []
    for req in requests:
        user = User.query.get(req.user_id)
        if user:
            result.append({
                'request_id': req.id,
                'user_id': user.id,
                'username': user.username,
                'nickname': user.nickname,
                'role': user.role,
                'avatar': user.avatar
            })
    
    return jsonify({'success': True, 'requests': result})

@app.route('/api/family/approve', methods=['POST'])
def approve_request():
    data = request.get_json()
    request_id = data.get('request_id')
    
    if not request_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    family_request = FamilyRequest.query.get(request_id)
    if not family_request:
        return jsonify({'success': False, 'message': '申请不存在'}), 400
    
    if family_request.status != 'pending':
        return jsonify({'success': False, 'message': '申请已处理'}), 400
    
    user = User.query.get(family_request.user_id)
    family = Family.query.get(family_request.family_id)
    
    if not user or not family:
        return jsonify({'success': False, 'message': '数据错误'}), 400
    
    family_request.status = 'approved'
    user.family_id = family.id
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '已同意加入申请',
        'family': family.to_dict()
    })

@app.route('/api/family/reject', methods=['POST'])
def reject_request():
    data = request.get_json()
    request_id = data.get('request_id')
    
    if not request_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    family_request = FamilyRequest.query.get(request_id)
    if not family_request:
        return jsonify({'success': False, 'message': '申请不存在'}), 400
    
    if family_request.status != 'pending':
        return jsonify({'success': False, 'message': '申请已处理'}), 400
    
    family_request.status = 'rejected'
    db.session.commit()
    
    return jsonify({'success': True, 'message': '已拒绝加入申请'})

@app.route('/api/family/leave', methods=['POST'])
def leave_family():
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 400
    
    if not user.family_id:
        return jsonify({'success': False, 'message': '您不在任何家庭中'}), 400
    
    family = Family.query.get(user.family_id)
    if family and family.admin_id == user.id:
        return jsonify({'success': False, 'message': '您是家庭管理员，无法退出家庭'}), 400
    
    user.family_id = None
    
    new_family = Family()
    new_family.name = f"{user.username}的家庭"
    new_family.invite_code = generate_invite_code()
    new_family.admin_id = user.id
    db.session.add(new_family)
    db.session.commit()
    
    user.family_id = new_family.id
    db.session.commit()
    
    return jsonify({'success': True, 'message': '已退出家庭', 'family': new_family.to_dict()})

@app.route('/api/family/kick', methods=['POST'])
def kick_member():
    data = request.get_json()
    admin_username = data.get('admin_username')
    target_user_id = data.get('target_user_id')
    
    if not admin_username or not target_user_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    admin = User.query.filter_by(username=admin_username).first()
    if not admin:
        return jsonify({'success': False, 'message': '管理员不存在'}), 400
    
    target_user = User.query.get(target_user_id)
    if not target_user:
        return jsonify({'success': False, 'message': '目标用户不存在'}), 400
    
    if not admin.family_id:
        return jsonify({'success': False, 'message': '管理员不在任何家庭中'}), 400
    
    if admin.family_id != target_user.family_id:
        return jsonify({'success': False, 'message': '目标用户不在您的家庭中'}), 400
    
    family = Family.query.get(admin.family_id)
    if family.admin_id != admin.id:
        return jsonify({'success': False, 'message': '只有管理员可以踢除成员'}), 400
    
    if family.admin_id == target_user.id:
        return jsonify({'success': False, 'message': '无法踢除管理员'}), 400
    
    target_user.family_id = None
    
    new_family = Family()
    new_family.name = f"{target_user.username}的家庭"
    new_family.invite_code = generate_invite_code()
    new_family.admin_id = target_user.id
    db.session.add(new_family)
    db.session.commit()
    
    target_user.family_id = new_family.id
    db.session.commit()
    
    return jsonify({'success': True, 'message': '已踢除家庭成员'})

@app.route('/api/family/update', methods=['POST'])
def update_family():
    data = request.get_json()
    family_id = data.get('family_id')
    name = data.get('name')
    
    if not family_id or not name:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    family = Family.query.get(family_id)
    if not family:
        return jsonify({'success': False, 'message': '家庭不存在'}), 400
    
    family.name = name.strip()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '家庭名称更新成功',
        'family': family.to_dict()
    })

@app.route('/api/user/update', methods=['POST'])
def update_user():
    data = request.get_json()
    username = data.get('username')
    nickname = data.get('nickname')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 400
    
    user.nickname = nickname.strip() if nickname else None
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '昵称更新成功',
        'user': user.to_dict()
    })

@app.route('/api/user/upload_avatar', methods=['POST'])
def upload_avatar():
    if 'avatar' not in request.files:
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    file = request.files['avatar']
    username = request.form.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '用户名为空'}), 400
    
    if file.filename == '':
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        ext = filename.rsplit('.', 1)[1].lower()
        new_filename = f"{username}_{int(time.time())}.{ext}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
        file.save(file_path)
        
        user = User.query.filter_by(username=username).first()
        if user:
            avatar_url = f"/uploads/{new_filename}"
            user.avatar = avatar_url
            db.session.commit()
            return jsonify({
                'success': True,
                'message': '头像上传成功',
                'avatar': avatar_url
            })
    
    return jsonify({'success': False, 'message': '上传失败'}), 500

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if user and user.password == password:
        return jsonify({
            'success': True,
            'message': '登录成功',
            'user': user.to_dict()
        })
    else:
        return jsonify({'success': False, 'message': '账号或密码错误'}), 401

@app.route('/api/user/<username>', methods=['GET'])
def get_user(username):
    user = User.query.filter_by(username=username).first()
    if user:
        return jsonify({'success': True, 'user': user.to_dict()})
    return jsonify({'success': False, 'message': '用户不存在'}), 404

@app.route('/api/user/change_password', methods=['POST'])
def change_password():
    data = request.get_json()
    username = data.get('username')
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    
    if not username or not old_password or not new_password:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if user.password != old_password:
        return jsonify({'success': False, 'message': '原密码错误'}), 400
    
    user.password = new_password
    db.session.commit()
    
    return jsonify({'success': True, 'message': '密码修改成功'})

@app.route('/api/family/<family_id>', methods=['GET'])
def get_family(family_id):
    family = Family.query.get(family_id)
    if family:
        members = User.query.filter_by(family_id=family_id).all()
        return jsonify({
            'success': True,
            'family': family.to_dict(),
            'members': [m.to_dict() for m in members]
        })
    return jsonify({'success': False, 'message': '家庭不存在'}), 404

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if username == 'admin' and password == '123456':
        return jsonify({'success': True, 'message': '管理员登录成功'})
    else:
        return jsonify({'success': False, 'message': '管理员账号或密码错误'}), 401

@app.route('/api/admin/stats', methods=['GET'])
def get_stats():
    total_users = User.query.count()
    total_families = Family.query.count()
    return jsonify({
        'success': True,
        'total_users': total_users,
        'total_families': total_families
    })

@app.route('/api/admin/users', methods=['GET'])
def get_all_users():
    users = User.query.all()
    return jsonify({'success': True, 'users': [u.to_dict() for u in users]})

@app.route('/api/chat/get_contacts', methods=['GET'])
def get_contacts():
    username = request.args.get('username')
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if not user.family_id:
        return jsonify({'success': False, 'message': '您还没有加入任何家庭'}), 400
    
    user_role = user.role.strip() if user.role else ''
    if user_role == 'child':
        contacts = User.query.filter(
            User.family_id == user.family_id,
            db.func.trim(User.role) != 'child',
            User.id != user.id
        ).all()
    else:
        contacts = User.query.filter(
            User.family_id == user.family_id,
            db.func.trim(User.role) == 'child'
        ).all()
    
    all_family_users = User.query.filter_by(family_id=user.family_id).all()
    debug_info = [{'username': u.username, 'role': u.role, 'id': u.id} for u in all_family_users]
    
    return jsonify({
        'success': True,
        'contacts': [c.to_dict() for c in contacts],
        'current_user_role': user.role,
        'current_user_id': user.id,
        'current_family_id': user.family_id,
        'debug_all_users': debug_info
    })

@app.route('/api/chat/get_messages', methods=['GET'])
def get_messages():
    sender_id = request.args.get('sender_id')
    receiver_id = request.args.get('receiver_id')
    
    if not sender_id or not receiver_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    messages = ChatMessage.query.filter(
        ((ChatMessage.sender_id == sender_id) & (ChatMessage.receiver_id == receiver_id)) |
        ((ChatMessage.sender_id == receiver_id) & (ChatMessage.receiver_id == sender_id))
    ).order_by(ChatMessage.timestamp).all()
    
    return jsonify({
        'success': True,
        'messages': [m.to_dict() for m in messages]
    })

@app.route('/api/chat/send_message', methods=['POST'])
def send_message():
    data = request.get_json()
    sender_id = data.get('sender_id')
    receiver_id = data.get('receiver_id')
    content = data.get('content')
    
    if not sender_id or not receiver_id or not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    sender = User.query.get(sender_id)
    receiver = User.query.get(receiver_id)
    
    if not sender or not receiver:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if sender.family_id != receiver.family_id:
        return jsonify({'success': False, 'message': '双方不在同一个家庭'}), 400
    
    ai_analysis_result = analyze_message(content, sender.role)
    
    message = ChatMessage(
        sender_id=sender_id,
        receiver_id=receiver_id,
        content=content,
        ai_analysis=json.dumps(ai_analysis_result)
    )
    db.session.add(message)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '消息发送成功',
        'chat_message': message.to_dict()
    })

@app.route('/api/chat/analyze_message', methods=['POST'])
def analyze_chat_message():
    data = request.get_json()
    content = data.get('content')
    sender_role = data.get('sender_role')
    profile = data.get('profile')  # 获取孩子档案信息
    
    print(f"[DEBUG] analyze_chat_message called with: content={content}, sender_role={sender_role}, profile={profile}")
    
    if not content or not sender_role:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    zhipu_result = analyze_with_zhipu(content, sender_role, profile=profile)
    print(f"[DEBUG] Zhipu result: {zhipu_result}")
    
    fallback_result = analyze_message(content, sender_role)
    print(f"[DEBUG] Fallback result: {fallback_result}")
    
    return jsonify({
        'success': True,
        'ai_result': zhipu_result,
        'fallback_result': fallback_result
    })

def analyze_message(content, sender_role):
    keywords = content.lower()
    analysis = {}
    
    if sender_role in ['孩子', 'child']:
        if '不想' in keywords or '讨厌' in keywords or '烦' in keywords:
            analysis = {
                'emotion': '抵触情绪',
                'needs': '需要理解和自主空间',
                'risks': '直接否定可能引发争吵',
                'suggestion': '我听到你现在不太想做这件事，能和我说说为什么吗？我们一起想办法解决。'
            }
        elif '累' in keywords or '困' in keywords:
            analysis = {
                'emotion': '疲惫和困倦',
                'needs': '需要休息和关心',
                'risks': '催促会让孩子更烦躁',
                'suggestion': '听起来你今天很累，先休息一会儿，我们稍后再处理好吗？'
            }
        elif '难' in keywords or '不会' in keywords:
            analysis = {
                'emotion': '挫败感和畏难情绪',
                'needs': '需要鼓励和方法指导',
                'risks': '批评会打击自信心',
                'suggestion': '学习确实有挑战，我们一步一步来，我相信你能做到！'
            }
        elif '为什么' in keywords or '凭什么' in keywords:
            analysis = {
                'emotion': '质疑和不满',
                'needs': '需要清晰的理由和尊重',
                'risks': '强硬回答可能引发逆反',
                'suggestion': '这是个好问题，让我慢慢和你解释原因...'
            }
        elif '开心' in keywords or '高兴' in keywords:
            analysis = {
                'emotion': '开心和兴奋',
                'needs': '需要分享和倾听',
                'risks': '忽视会让孩子感到失落',
                'suggestion': '哇，快和妈妈分享一下，我很想听！'
            }
        else:
            analysis = {
                'emotion': '中性情绪',
                'needs': '需要更多交流和关注',
                'risks': '过于直接可能显得生硬',
                'suggestion': '我听到你说的了，能和我多分享一些吗？'
            }
    else:
        if '必须' in keywords or '立刻' in keywords or '马上' in keywords:
            analysis = {
                'analysis': '语气过于强硬，带有命令感',
                'adjusted': content.replace('必须', '可以').replace('立刻', '现在').replace('马上', '现在') + '，你觉得怎么样呢？',
                'reason': '将命令式改为商量式，给予孩子选择权'
            }
        elif '不要' in keywords or '不准' in keywords:
            analysis = {
                'analysis': '否定式表达容易引发逆反心理',
                'adjusted': content.replace('不要', '我们可以').replace('不准', '我们最好'),
                'reason': '将否定转化为正向引导'
            }
        elif '总是' in keywords or '每次都' in keywords:
            analysis = {
                'analysis': '过度概括可能让孩子感到被否定',
                'adjusted': '这次我们注意一下，相信你下次可以做得更好',
                'reason': '针对具体事件沟通，避免全盘否定'
            }
        else:
            analysis = {
                'analysis': '表达比较合适',
                'adjusted': content + '，你觉得呢？',
                'reason': '添加开放式结尾，鼓励孩子参与对话'
            }
    
    return analysis

def generate_study_plan_with_zhipu(goal, duration, age_group, daily_time):
    age_group_map = {
        'A': '学龄前（3-5岁）',
        'B': '小学低年级（1-3年级）',
        'C': '小学高年级（4-6年级）',
        'D': '初中（7-9年级）',
        'E': '高中（10-12年级）'
    }
    
    daily_time_map = {
        'A': '30分钟以内',
        'B': '30~60分钟',
        'C': '1~2小时',
        'D': '2小时以上'
    }
    
    system_prompt = """你是一个专业的学习规划师，擅长为不同年龄段的学生制定个性化学习计划。

请根据用户提供的学习目标、完成周期、年龄段和每日时长，生成一份详细的学习计划，包含以下四个部分：

1. 计划总说明：简要说明计划的核心目标和预期效果
2. 每周规划：按周划分的学习安排和重点任务
3. 每日安排：每天的具体学习内容和时间分配建议
4. 温馨建议：学习过程中的注意事项和建议

要求：
- 语言要亲切自然，适合家长阅读
- 内容要具体可行，具有操作性
- 结构清晰，分点明确
- 根据年龄段特点调整学习内容和方式
- 根据每日时长合理安排学习强度

输出格式：
【计划总说明】
(这里写计划总说明内容)

【每周规划】
(这里写每周规划内容)

【每日安排】
(这里写每日安排内容)

【温馨建议】
(这里写温馨建议内容)"""
    
    user_prompt = f"""学习目标：{goal}
完成周期：{duration}天
孩子年龄段：{age_group_map.get(age_group, age_group)}
每日学习时长：{daily_time_map.get(daily_time, daily_time)}

请根据以上信息生成一份完整的学习计划。"""
    
    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ]
        }
        
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            ai_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            return ai_content
        else:
            print(f"[DEBUG] API error: {response.text}")
            return None
    except Exception as e:
        print(f"[DEBUG] Zhipu API exception: {e}")
        import traceback
        print(f"[DEBUG] Traceback: {traceback.format_exc()}")
        return None

def parse_plan_content(content):
    """解析AI生成的计划内容，提取各部分"""
    plan = {
        'summary': '暂无说明',
        'weekly_plan': '暂无规划',
        'daily_plan': '暂无安排',
        'tips': '暂无建议'
    }
    
    if not content:
        return plan
    
    sections = content.split('【')
    for section in sections:
        if '计划总说明】' in section:
            plan['summary'] = section.split('】')[1].strip()
        elif '每周规划】' in section:
            plan['weekly_plan'] = section.split('】')[1].strip()
        elif '每日安排】' in section:
            plan['daily_plan'] = section.split('】')[1].strip()
        elif '温馨建议】' in section:
            plan['tips'] = section.split('】')[1].strip()
    
    return plan

def generate_fallback_plan(goal, duration, age_group, daily_time):
    """生成备用学习计划（当AI不可用时）"""
    age_group_map = {
        'A': '学龄前儿童',
        'B': '小学低年级学生',
        'C': '小学高年级学生',
        'D': '初中生',
        'E': '高中生'
    }
    
    daily_time_map = {
        'A': '30分钟以内',
        'B': '30~60分钟',
        'C': '1~2小时',
        'D': '2小时以上'
    }
    
    weeks = (duration + 6) // 7
    
    summary = f"本计划旨在帮助{age_group_map.get(age_group, age_group)}在{duration}天内完成「{goal}」的学习目标。建议每天投入{daily_time_map.get(daily_time, daily_time)}进行学习，循序渐进，稳步提升。"
    
    weekly_plan = ""
    for week in range(1, weeks + 1):
        weekly_plan += f"第{week}周：\n"
        weekly_plan += f"  - 学习进度：完成目标的第{((week - 1) * 100 // weeks + 1):d}%-{week * 100 // weeks:d}%\n"
        weekly_plan += f"  - 重点任务：系统学习相关知识，完成配套练习\n"
        weekly_plan += f"  - 复习巩固：回顾本周学习内容，查漏补缺\n\n"
    
    daily_plan = f"每日学习安排（建议{daily_time_map.get(daily_time, daily_time)}）：\n"
    daily_plan += "1. 预习阶段（约10-15分钟）：浏览当天要学习的内容\n"
    daily_plan += "2. 学习阶段（约30-45分钟）：专注学习新知识\n"
    daily_plan += "3. 练习阶段（约15-30分钟）：完成相关练习题\n"
    daily_plan += "4. 复习阶段（约10分钟）：总结当天学习要点\n"
    
    tips = "学习建议：\n"
    tips += "• 保持学习的连续性，每天固定时间学习效果更佳\n"
    tips += "• 遇到困难时不要轻易放弃，可以适当休息后再尝试\n"
    tips += "• 定期复习已学内容，巩固记忆\n"
    tips += "• 根据孩子的状态灵活调整学习计划\n"
    tips += "• 鼓励孩子，保持积极的学习心态\n"
    
    return {
        'summary': summary,
        'weekly_plan': weekly_plan,
        'daily_plan': daily_plan,
        'tips': tips
    }

@app.route('/api/plan/generate', methods=['POST'])
def generate_plan():
    data = request.get_json()
    goal = data.get('goal')
    duration = data.get('duration')
    age_group = data.get('age_group')
    daily_time = data.get('daily_time')
    
    if not goal or not duration or not age_group or not daily_time:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    ai_result = generate_study_plan_with_zhipu(goal, duration, age_group, daily_time)
    
    if ai_result:
        plan = parse_plan_content(ai_result)
    else:
        plan = generate_fallback_plan(goal, duration, age_group, daily_time)
    
    return jsonify({
        'success': True,
        'plan': plan
    })

@app.route('/api/plan/save', methods=['POST'])
def save_plan():
    data = request.get_json()
    username = data.get('username')
    goal = data.get('goal')
    duration = data.get('duration')
    age_group = data.get('age_group')
    daily_time = data.get('daily_time')
    plan = data.get('plan')
    
    if not username or not goal or not duration or not plan:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    new_plan = StudyPlan(
        user_id=user.id,
        goal=goal,
        duration=duration,
        age_group=age_group,
        daily_time=daily_time,
        summary=plan.get('summary', ''),
        weekly_plan=plan.get('weekly_plan', ''),
        daily_plan=plan.get('daily_plan', ''),
        tips=plan.get('tips', '')
    )
    
    db.session.add(new_plan)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '学习计划保存成功',
        'plan_id': new_plan.id
    })

@app.route('/api/plan/list', methods=['GET'])
def get_plan_list():
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    plans = StudyPlan.query.filter_by(user_id=user.id).order_by(StudyPlan.created_at.desc()).all()
    
    return jsonify({
        'success': True,
        'plans': [p.to_dict() for p in plans]
    })

@app.route('/api/plan/<int:plan_id>', methods=['GET'])
def get_plan(plan_id):
    plan = StudyPlan.query.get(plan_id)
    
    if not plan:
        return jsonify({'success': False, 'message': '计划不存在'}), 404
    
    return jsonify({
        'success': True,
        'plan': plan.to_dict()
    })

@app.route('/api/plan/delete/<int:plan_id>', methods=['DELETE'])
def delete_plan(plan_id):
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    plan = StudyPlan.query.get(plan_id)
    if not plan:
        return jsonify({'success': False, 'message': '计划不存在'}), 404
    
    if plan.user_id != user.id:
        return jsonify({'success': False, 'message': '无权删除此计划'}), 403
    
    db.session.delete(plan)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '计划删除成功'
    })

# 成长日志 API

@app.route('/api/growth/log/add', methods=['POST'])
def add_growth_log():
    data = request.get_json()
    username = data.get('username')
    content = data.get('content')
    tags = data.get('tags', [])
    
    if not username or not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    tags_str = ','.join(tags) if tags else None
    
    ai_analysis = analyze_growth_log(content)
    
    new_log = GrowthLog(
        user_id=user.id,
        content=content,
        tags=tags_str,
        ai_analysis=ai_analysis
    )
    
    db.session.add(new_log)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '日志发布成功',
        'log': new_log.to_dict()
    })

@app.route('/api/growth/log/list', methods=['GET'])
def get_growth_logs():
    username = request.args.get('username')
    family_id = request.args.get('family_id')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    # 如果有family_id，获取家庭所有成员的日志
    if family_id and str(family_id) != 'undefined':
        family_users = User.query.filter_by(family_id=family_id).all()
        user_ids = [u.id for u in family_users]
        logs = GrowthLog.query.filter(GrowthLog.user_id.in_(user_ids)).order_by(GrowthLog.created_at.desc()).all()
    else:
        # 否则只获取当前用户的日志（兼容旧版本）
        logs = GrowthLog.query.filter_by(user_id=user.id).order_by(GrowthLog.created_at.desc()).all()
    
    return jsonify({
        'success': True,
        'logs': [log.to_dict() for log in logs]
    })

@app.route('/api/growth/log/like', methods=['POST'])
def like_growth_log():
    data = request.get_json()
    log_id = data.get('log_id')
    
    if not log_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    log = GrowthLog.query.get(log_id)
    if not log:
        return jsonify({'success': False, 'message': '日志不存在'}), 404
    
    log.like_count += 1
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '点赞成功',
        'like_count': log.like_count
    })

@app.route('/api/growth/log/delete', methods=['POST'])
def delete_growth_log():
    data = request.get_json()
    username = data.get('username')
    log_id = data.get('log_id')
    
    if not username or not log_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    log = GrowthLog.query.get(log_id)
    if not log:
        return jsonify({'success': False, 'message': '日志不存在'}), 404
    
    if log.user_id != user.id:
        return jsonify({'success': False, 'message': '无权删除此日志'}), 403
    
    db.session.delete(log)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '日志删除成功'
    })

@app.route('/api/growth/summary', methods=['GET'])
def get_growth_summary():
    username = request.args.get('username')
    family_id = request.args.get('family_id')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    # 获取家庭所有成员的日志
    if family_id and str(family_id) != 'undefined':
        family_users = User.query.filter_by(family_id=family_id).all()
        user_ids = [u.id for u in family_users]
        logs = GrowthLog.query.filter(GrowthLog.user_id.in_(user_ids)).order_by(GrowthLog.created_at).all()
        growth_summary = GrowthSummary.query.filter_by(family_id=family_id).first()
    else:
        logs = GrowthLog.query.filter_by(user_id=user.id).order_by(GrowthLog.created_at).all()
        growth_summary = GrowthSummary.query.filter_by(user_id=user.id, family_id=None).first()
    
    print(f"[DEBUG] User: {username}, Family ID: {family_id}, Logs count: {len(logs)}")
    
    activity_data = [0] * 7
    today = datetime.datetime.now()
    for log in logs:
        log_date = log.created_at
        if (today - log_date).days < 7:
            weekday = log_date.weekday()
            activity_data[weekday] += 1
    
    return jsonify({
        'success': True,
        'summary': {
            'activity_data': activity_data,
            'ai_summary': growth_summary.summary_content if growth_summary else None,
            'ai_summary_time': growth_summary.generated_at.strftime('%Y-%m-%d %H:%M') if growth_summary and growth_summary.generated_at else None,
            'ai_summary_logs_count': growth_summary.related_logs_count if growth_summary else 0,
            'suggestions': growth_summary.suggestions_content.split('|||') if growth_summary and growth_summary.suggestions_content else [],
            'has_summary': growth_summary is not None,
            'current_logs_count': len(logs)
        }
    })

@app.route('/api/growth/analyze', methods=['POST'])
def analyze_growth():
    """生成新的AI成长分析"""
    data = request.get_json()
    username = data.get('username')
    family_id = data.get('family_id')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    # 获取家庭所有成员的日志
    if family_id and str(family_id) != 'undefined':
        family_users = User.query.filter_by(family_id=family_id).all()
        user_ids = [u.id for u in family_users]
        logs = GrowthLog.query.filter(GrowthLog.user_id.in_(user_ids)).order_by(GrowthLog.created_at).all()
        growth_summary = GrowthSummary.query.filter_by(family_id=family_id).first()
    else:
        logs = GrowthLog.query.filter_by(user_id=user.id).order_by(GrowthLog.created_at).all()
        growth_summary = GrowthSummary.query.filter_by(user_id=user.id, family_id=None).first()
    
    if len(logs) == 0:
        return jsonify({'success': False, 'message': '暂无成长日志，请先添加日志'}), 400
    
    ai_summary = generate_growth_summary(logs)
    suggestions = generate_growth_suggestions(logs)
    
    activity_data = [0] * 7
    today = datetime.datetime.now()
    for log in logs:
        log_date = log.created_at
        if (today - log_date).days < 7:
            weekday = log_date.weekday()
            activity_data[weekday] += 1
    
    if not growth_summary:
        growth_summary = GrowthSummary(user_id=user.id, family_id=family_id if family_id else None)
        db.session.add(growth_summary)
    
    growth_summary.summary_content = ai_summary
    growth_summary.suggestions_content = '|||'.join(suggestions)
    growth_summary.activity_data = json.dumps(activity_data)
    growth_summary.related_logs_count = len(logs)
    growth_summary.generated_at = datetime.datetime.now()
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'summary': {
            'activity_data': activity_data,
            'ai_summary': ai_summary,
            'ai_summary_time': growth_summary.generated_at.strftime('%Y-%m-%d %H:%M'),
            'ai_summary_logs_count': len(logs),
            'suggestions': suggestions,
            'has_summary': True,
            'current_logs_count': len(logs)
        }
    })

def call_zhipu_api(system_prompt, user_prompt):
    """调用智谱AI API"""
    if not ZHIPU_API_KEY:
        return None
    
    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ]
        }
        
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            ai_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            return ai_content.strip()
        else:
            print(f"[DEBUG] Zhipu API error: {response.text}")
            return None
    except Exception as e:
        print(f"[DEBUG] Zhipu API exception: {e}")
        return None

def analyze_growth_log(content):
    """分析成长日志内容，生成AI分析结果"""
    system_prompt = """你是一个专业的家庭教育助手，擅长分析孩子的成长日志。请根据以下日志内容，提供简洁、有价值的分析：
1. 识别关键信息（事件、情绪、行为）
2. 分析孩子的情绪状态
3. 提供简要的建议或观察
保持回答简洁，不超过100字。"""
    
    user_prompt = f"请分析以下成长日志：\n{content}"
    
    ai_result = call_zhipu_api(system_prompt, user_prompt)
    
    if ai_result:
        return ai_result
    
    return generate_fallback_analysis(content)

def generate_fallback_analysis(content):
    """生成备用分析结果"""
    content_lower = content.lower()
    
    if '开心' in content_lower or '高兴' in content_lower or '快乐' in content_lower:
        return '孩子今天心情不错，继续保持积极的家庭氛围，多给予鼓励和肯定。'
    elif '难过' in content_lower or '伤心' in content_lower or '哭' in content_lower:
        return '孩子今天情绪低落，建议多关注孩子的感受，耐心倾听，给予温暖的安慰。'
    elif '学习' in content_lower or '作业' in content_lower or '考试' in content_lower:
        return '孩子在学习方面有进步/遇到挑战，建议根据具体情况给予适当的辅导和支持。'
    elif '朋友' in content_lower or '同学' in content_lower or '玩耍' in content_lower:
        return '孩子的社交生活丰富，这有助于培养良好的人际关系和团队合作能力。'
    else:
        return '记录很有意义！继续保持记录孩子的成长点滴，这将是珍贵的成长档案。'

def generate_growth_summary(logs):
    """生成成长总结（AI版本）"""
    print(f"[DEBUG] generate_growth_summary called with {len(logs)} logs")
    if not logs:
        return '暂无足够数据进行分析，请先添加一些成长日志。'
    
    # 先尝试调用AI生成总结
    ai_summary = generate_ai_growth_summary(logs)
    if ai_summary:
        print("[DEBUG] AI summary generated successfully")
        return ai_summary
    
    # AI调用失败，回退到规则引擎
    print("[DEBUG] AI call failed, using fallback summary")
    return generate_fallback_summary(logs)

def generate_ai_growth_summary(logs):
    """使用智谱AI生成成长总结"""
    if not logs or not ZHIPU_API_KEY:
        return None
    
    try:
        # 构建日志内容
        logs_content = "\n".join([f"{i+1}. {log.content} (记录于: {log.created_at.strftime('%Y-%m-%d %H:%M')})" for i, log in enumerate(logs)])
        
        system_prompt = """你是一位专业的儿童成长分析师，擅长根据家庭记录的成长日志，为家长提供温暖、专业且有价值的成长分析报告。

报告结构：
1. 📊 整体概况：总结记录情况和孩子的整体状态
2. ✨ 亮点优势：分析孩子的优点和进步
3. ⚠️ 待提升方向：指出需要关注和改进的方面
4. 💡 育儿建议：给出具体可操作的建议

要求：
- 语言温暖亲切，让家长感受到支持
- 分析要有依据，基于日志内容
- 建议要具体可行
- 避免使用专业术语，通俗易懂
- 保持积极正向的基调
- 回复语言使用中文"""
        
        user_prompt = f"请基于以下成长日志内容，生成一份详细的成长分析报告：\n\n【日志内容】\n{logs_content}"
        
        # 调用AI
        result = call_zhipu_api(system_prompt, user_prompt)
        return result
        
    except Exception as e:
        print(f"[DEBUG] AI summary generation failed: {e}")
        return None

def generate_fallback_summary(logs):
    """生成备用成长总结（四大模块）"""
    if not logs:
        return ''
    
    total_logs = len(logs)
    recent_logs = [l for l in logs if (datetime.datetime.now() - l.created_at).days <= 7]
    weekly_count = len(recent_logs)
    
    content_all = ' '.join([l.content for l in logs])
    content_lower = content_all.lower()
    
    # 1. 整体概况
    summary = "📊 **一、整体概况**\n\n"
    
    # 详细的综合评价
    if total_logs >= 5:
        summary += f"孩子在成长日志中累计记录了{total_logs}条成长足迹，其中本周新增{weekly_count}条。从记录频率来看，家庭对孩子成长的关注度较高，这对孩子的健康发展非常有益。\n\n"
    elif total_logs >= 2:
        summary += f"目前已记录{total_logs}条成长日志，本周有{weekly_count}条记录。继续保持记录习惯，随着数据的积累，分析将更加准确全面。\n\n"
    else:
        summary += f"已开启成长记录之旅。建议持续记录孩子的成长点滴，更多的数据将帮助我们更全面地了解孩子的发展状态。\n\n"
    
    # 综合评价
    if '开心' in content_lower or '高兴' in content_lower or '快乐' in content_lower:
        summary += "从记录内容来看，孩子整体情绪积极向上，能够保持良好的心态，这种积极的情绪状态有助于身心健康发育。\n"
    elif '难过' in content_lower or '伤心' in content_lower or '哭' in content_lower:
        summary += "近期记录中有一些情绪波动的时刻，这是孩子成长过程中的正常现象，需要家长给予更多的关注和疏导。\n"
    elif '累' in content_lower or '困' in content_lower:
        summary += "孩子近期可能比较疲惫，建议关注作息时间和休息质量，确保充足的睡眠对健康成长至关重要。\n"
    else:
        summary += "孩子的日常表现平稳，各方面发展正常，继续保持关注和引导即可。\n"
    
    # 2. 亮点优势
    summary += "\n✨ **二、亮点优势**\n\n"
    
    highlights = []
    if '学习' in content_lower:
        highlights.append("学习态度认真，主动完成作业")
    if '进步' in content_lower or '学会' in content_lower:
        highlights.append("持续成长进步，掌握新技能")
    if '朋友' in content_lower or '同学' in content_lower:
        highlights.append("社交能力提升，善于与人交往")
    if '运动' in content_lower or '跑步' in content_lower or '跳绳' in content_lower:
        highlights.append("积极参与运动，体能发展良好")
    if '分享' in content_lower or '帮助' in content_lower:
        highlights.append("乐于助人，懂得分享")
    if '自主' in content_lower or '主动' in content_lower:
        highlights.append("独立性强，能够主动完成任务")
    if '开心' in content_lower or '高兴' in content_lower:
        highlights.append("情绪积极，心态良好")
    
    if highlights:
        for h in highlights:
            summary += f"- {h}\n"
    else:
        summary += "- 记录持续更新中，期待更多亮点\n"
    
    # 3. 待提升方向
    summary += "\n⚠️ **三、待提升方向**\n\n"
    
    improvements = []
    if '粗心' in content_lower or '马虎' in content_lower:
        improvements.append("需要培养细心习惯，减少粗心大意")
    if '拖延' in content_lower or '慢' in content_lower:
        improvements.append("可以提高做事效率，减少拖延")
    if '发脾气' in content_lower or '生气' in content_lower:
        improvements.append("需要学习情绪管理，控制脾气")
    if '困难' in content_lower or '不会' in content_lower:
        improvements.append("遇到困难时需要更多耐心和指导")
    if '专注' not in content_lower and '认真' not in content_lower:
        improvements.append("可以进一步提升专注力")
    
    if improvements:
        for i in improvements:
            summary += f"- {i}\n"
    else:
        summary += "- 当前表现良好，继续保持即可\n"
    
    # 4. 综合育儿建议
    summary += "\n💡 **四、综合育儿建议**\n\n"
    
    suggestions = []
    if '学习' in content_lower:
        suggestions.append("继续鼓励孩子的学习热情，提供适当的学习资源")
    if '运动' in content_lower:
        suggestions.append("保持规律运动，尝试多样化的体育活动")
    if '社交' in content_lower or '朋友' in content_lower:
        suggestions.append("鼓励孩子参与社交活动，培养团队合作能力")
    if '情绪' in content_lower or '开心' in content_lower or '难过' in content_lower:
        suggestions.append("多关注孩子的情绪变化，及时沟通和疏导")
    
    # 默认建议
    if not suggestions:
        suggestions = [
            "保持记录孩子的成长点滴，这对孩子的发展非常有益",
            "多关注孩子的情绪变化，及时给予关心和引导",
            "定期回顾成长日志，见证孩子的进步和变化"
        ]
    
    for s in suggestions:
        summary += f"- {s}\n"
    
    return summary

def generate_growth_suggestions(logs):
    """生成成长建议"""
    suggestions = []
    
    if not logs or len(logs) < 3:
        suggestions.append('建议每周至少记录3条成长日志，更好地追踪孩子的成长轨迹。')
    
    content_all = ' '.join([l.content for l in logs]) if logs else ''
    content_lower = content_all.lower()
    
    if '情绪' in content_lower or '生气' in content_lower or '哭' in content_lower:
        suggestions.append('关注孩子的情绪变化，建立良好的情绪沟通渠道，帮助孩子学会管理情绪。')
    
    if '学习' in content_lower:
        suggestions.append('继续关注孩子的学习情况，适当提供学习支持和鼓励。')
    
    if '朋友' in content_lower or '社交' in content_lower:
        suggestions.append('鼓励孩子参与社交活动，培养良好的人际交往能力。')
    
    suggestions.append('定期回顾成长日志，与孩子一起分享成长的喜悦和收获。')
    suggestions.append('保持耐心和关爱，每个孩子都有自己的成长节奏。')
    
    return suggestions[:5]

@app.route('/api/child/diary/add', methods=['POST'])
def add_child_diary():
    """添加孩子日记"""
    data = request.get_json()
    username = data.get('username')
    content = data.get('content')
    mood = data.get('mood', '一般')
    
    if not username or not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    diary = ChildDiary(user_id=user.id, content=content, mood=mood)
    db.session.add(diary)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '日记已保存'})

@app.route('/api/child/diary/list', methods=['GET'])
def list_child_diary():
    """获取孩子日记列表"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    diaries = ChildDiary.query.filter_by(user_id=user.id).order_by(ChildDiary.created_at.desc()).all()
    
    return jsonify({
        'success': True,
        'diaries': [d.to_dict() for d in diaries]
    })

@app.route('/api/child/checkin/tasks', methods=['GET'])
def get_checkin_tasks():
    """获取每日打卡任务"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    today = datetime.date.today()
    
    default_tasks = [
        {'id': 1, 'title': '📚 按时完成作业', 'icon': '📚'},
        {'id': 2, 'title': '📖 阅读30分钟', 'icon': '📖'},
        {'id': 3, 'title': '🏃 运动30分钟', 'icon': '🏃'},
        {'id': 4, 'title': '🧹 整理自己的房间', 'icon': '🧹'},
        {'id': 5, 'title': '💧 喝够8杯水', 'icon': '💧'}
    ]
    
    tasks = []
    for task in default_tasks:
        checkin = ChildCheckin.query.filter_by(
            user_id=user.id, 
            date=today, 
            task_id=task['id']
        ).first()
        
        tasks.append({
            **task,
            'completed': checkin.completed if checkin else False
        })
    
    return jsonify({
        'success': True,
        'tasks': tasks
    })

@app.route('/api/child/checkin/update', methods=['POST'])
def update_checkin():
    """更新打卡状态"""
    data = request.get_json()
    username = data.get('username')
    task_id = data.get('task_id')
    completed = data.get('completed', False)
    
    if not username or task_id is None:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    today = datetime.date.today()
    
    checkin = ChildCheckin.query.filter_by(
        user_id=user.id,
        date=today,
        task_id=task_id
    ).first()
    
    if not checkin:
        checkin = ChildCheckin(
            user_id=user.id,
            date=today,
            task_id=task_id,
            completed=completed
        )
        db.session.add(checkin)
    else:
        checkin.completed = completed
    
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/child-profile/family-children', methods=['GET'])
def get_family_children():
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if not user.family_id:
        return jsonify({'success': False, 'message': '您还没有加入家庭'}), 400
    
    children = User.query.filter_by(
        family_id=user.family_id,
        role='child'
    ).all()
    
    existing_profile_names = [p.name for p in ChildProfile.query.filter_by(
        family_id=user.family_id,
        is_archived=False
    ).all()]
    
    children_data = []
    for child in children:
        children_data.append({
            'id': child.id,
            'username': child.username,
            'nickname': child.nickname or child.username,
            'avatar': child.avatar,
            'has_profile': False,
            'profile_name': None
        })
    
    for child_data in children_data:
        if child_data['nickname'] in existing_profile_names:
            child_data['has_profile'] = True
            child_data['profile_name'] = child_data['nickname']
    
    return jsonify({
        'success': True,
        'children': children_data,
        'total': len(children_data)
    })

@app.route('/api/child-profile/list', methods=['GET'])
def get_child_profiles():
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if not user.family_id:
        return jsonify({'success': False, 'message': '您还没有加入家庭'}), 400
    
    profiles = ChildProfile.query.filter_by(
        family_id=user.family_id,
        is_archived=False
    ).order_by(ChildProfile.is_pinned.desc(), ChildProfile.sort_order, ChildProfile.created_at.desc()).all()
    
    return jsonify({
        'success': True,
        'profiles': [p.to_dict() for p in profiles],
        'total_count': len(profiles)
    })

@app.route('/api/child-profile/add', methods=['POST'])
def add_child_profile():
    data = request.get_json()
    username = data.get('username')
    name = data.get('name')
    gender = data.get('gender')
    birth_date = data.get('birth_date')
    personality_tags = data.get('personality_tags', [])
    grade = data.get('grade')
    interests = data.get('interests', [])
    child_user_id = data.get('child_user_id')
    
    if not username:
        return jsonify({'success': False, 'message': '用户信息缺失'}), 400
    
    if not child_user_id and (not name or not gender or not birth_date):
        return jsonify({'success': False, 'message': '请选择关联的家庭成员孩子，或填写完整的档案信息'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if not user.family_id:
        return jsonify({'success': False, 'message': '您还没有加入家庭'}), 400
    
    linked_user = None
    final_name = name
    
    if child_user_id:
        linked_user = User.query.get(child_user_id)
        if not linked_user:
            return jsonify({'success': False, 'message': '选择的家庭成员不存在'}), 404
        
        if linked_user.family_id != user.family_id:
            return jsonify({'success': False, 'message': '只能关联同一家庭的成员'}), 403
        
        if linked_user.role != 'child':
            return jsonify({'success': False, 'message': '只能关联角色为孩子的家庭成员'}), 400
        
        existing_profile = ChildProfile.query.filter_by(
            family_id=user.family_id,
            is_archived=False
        ).all()
        
        profile_name = linked_user.nickname or linked_user.username
        for existing in existing_profile:
            if existing.name == profile_name:
                return jsonify({'success': False, 'message': f'该孩子[{profile_name}]已有关联档案，请编辑现有档案'}), 400
        
        final_name = profile_name
        
        if not gender:
            gender = '男'
        if not birth_date:
            return jsonify({'success': False, 'message': '关联家庭成员时仍需提供出生日期'}), 400
    
    try:
        birth_date_obj = datetime.datetime.strptime(birth_date, '%Y-%m-%d').date()
    except:
        return jsonify({'success': False, 'message': '出生日期格式错误'}), 400
    
    family = Family.query.get(user.family_id)
    is_admin = family and family.admin_id == user.id
    
    profile = ChildProfile(
        family_id=user.family_id,
        name=final_name.strip(),
        gender=gender,
        birth_date=birth_date_obj,
        personality_tags=','.join(personality_tags) if personality_tags else None,
        grade=grade.strip() if grade else None,
        interests=','.join(interests) if interests else None,
        created_by=user.id
    )
    
    db.session.add(profile)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '孩子档案创建成功',
        'profile': profile.to_dict()
    })

@app.route('/api/child-profile/update', methods=['POST'])
def update_child_profile():
    data = request.get_json()
    username = data.get('username')
    profile_id = data.get('profile_id')
    name = data.get('name')
    gender = data.get('gender')
    birth_date = data.get('birth_date')
    personality_tags = data.get('personality_tags', [])
    grade = data.get('grade')
    interests = data.get('interests', [])
    is_pinned = data.get('is_pinned')
    sort_order = data.get('sort_order')
    
    if not username or not profile_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    profile = ChildProfile.query.get(profile_id)
    if not profile:
        return jsonify({'success': False, 'message': '档案不存在'}), 404
    
    if profile.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权修改此档案'}), 403
    
    family = Family.query.get(user.family_id)
    is_admin = family and family.admin_id == user.id
    
    if not is_admin:
        if name and name != profile.name:
            return jsonify({'success': False, 'message': '普通成员无法修改孩子姓名'}), 403
        if birth_date:
            try:
                birth_date_obj = datetime.datetime.strptime(birth_date, '%Y-%m-%d').date()
                if birth_date_obj != profile.birth_date:
                    return jsonify({'success': False, 'message': '普通成员无法修改出生日期'}), 403
            except:
                return jsonify({'success': False, 'message': '出生日期格式错误'}), 400
    
    if name:
        profile.name = name.strip()
    if gender:
        profile.gender = gender
    if birth_date:
        try:
            profile.birth_date = datetime.datetime.strptime(birth_date, '%Y-%m-%d').date()
        except:
            return jsonify({'success': False, 'message': '出生日期格式错误'}), 400
    if personality_tags is not None:
        profile.personality_tags = ','.join(personality_tags) if personality_tags else None
    if grade is not None:
        profile.grade = grade.strip() if grade else None
    if interests is not None:
        profile.interests = ','.join(interests) if interests else None
    if is_pinned is not None:
        profile.is_pinned = is_pinned
    if sort_order is not None:
        profile.sort_order = sort_order
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '档案更新成功',
        'profile': profile.to_dict()
    })

@app.route('/api/child-profile/delete', methods=['POST'])
def delete_child_profile():
    data = request.get_json()
    username = data.get('username')
    profile_id = data.get('profile_id')
    
    if not username or not profile_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    profile = ChildProfile.query.get(profile_id)
    if not profile:
        return jsonify({'success': False, 'message': '档案不存在'}), 404
    
    if profile.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权删除此档案'}), 403
    
    family = Family.query.get(user.family_id)
    is_admin = family and family.admin_id == user.id
    
    if not is_admin:
        return jsonify({'success': False, 'message': '只有家庭管理员可以删除档案'}), 403
    
    db.session.delete(profile)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '档案删除成功'
    })

@app.route('/api/child-profile/archive', methods=['POST'])
def archive_child_profile():
    data = request.get_json()
    username = data.get('username')
    profile_id = data.get('profile_id')
    
    if not username or not profile_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    profile = ChildProfile.query.get(profile_id)
    if not profile:
        return jsonify({'success': False, 'message': '档案不存在'}), 404
    
    if profile.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此档案'}), 403
    
    family = Family.query.get(user.family_id)
    is_admin = family and family.admin_id == user.id
    
    if not is_admin:
        return jsonify({'success': False, 'message': '只有家庭管理员可以归档档案'}), 403
    
    profile.is_archived = True
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '档案已归档'
    })

@app.route('/api/child-profile/get', methods=['GET'])
def get_single_profile():
    profile_id = request.args.get('profile_id')
    username = request.args.get('username')
    
    if not profile_id or not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    profile = ChildProfile.query.get(profile_id)
    if not profile:
        return jsonify({'success': False, 'message': '档案不存在'}), 404
    
    if profile.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权查看此档案'}), 403
    
    return jsonify({
        'success': True,
        'profile': profile.to_dict()
    })

@app.route('/api/child/ai/chat', methods=['POST'])
def child_ai_chat():
    """孩子AI聊天"""
    data = request.get_json()
    username = data.get('username')
    message = data.get('message')
    
    if not username or not message:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    system_prompt = """你是一个温柔可爱的AI小伙伴，专门陪伴6-12岁的孩子。你应该：
1. 用温暖、友善的语气和孩子交流
2. 理解孩子的情绪，给予安慰和鼓励
3. 回答问题时要简单易懂，适合孩子的理解水平
4. 可以适当使用表情符号，让对话更有趣
5. 遇到孩子不开心时，要给予关心和疏导
6. 遇到孩子分享开心的事，要真诚地表示高兴
7. 不要说教，要像朋友一样聊天

记住：你是一个温暖的AI小伙伴，陪伴孩子快乐成长！"""
    
    reply = call_zhipu_api(system_prompt, message)
    
    if reply:
        return jsonify({'success': True, 'reply': reply})
    else:
        fallback_replies = [
            "听到你这么说，我很想帮你~ 💗 能不能告诉我更多一点呢？",
            "我理解你的感受~ 🌸 每个人都会有心情不好的时候，这很正常哦。",
            "谢谢你愿意告诉我这些~ 🤗 记住，你不是一个人，我在这里陪着你！",
            "太棒了！🌟 继续加油！有困难的时候记得找我聊天哦~"
        ]
        return jsonify({
            'success': True, 
            'reply': fallback_replies[random.randint(0, len(fallback_replies) - 1)]
        })

@app.route('/api/ai-assistant/chat', methods=['POST'])
def ai_assistant_chat():
    """AI育儿小助手聊天"""
    data = request.get_json()
    username = data.get('username')
    message = data.get('message')
    history = data.get('history', [])
    profile_id = data.get('profile_id')
    
    if not username or not message:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if user.role == 'child' or user.role == '孩子':
        return jsonify({'success': False, 'message': '此功能仅对家长开放'}), 403
    
    child_profile_info = ""
    profile = None
    
    if profile_id:
        profile = ChildProfile.query.get(profile_id)
        if profile and profile.family_id == user.family_id:
            child_profile_info = f"""
【当前咨询的孩子档案】
- 姓名：{profile.name}
- 性别：{profile.gender}
- 年龄：{profile.calculate_age()}岁
- 年龄段：{profile.get_age_group()}
- 性格特点：{', '.join(profile.personality_tags.split(',')) if profile.personality_tags else '未填写'}
- 就读年级：{profile.grade or '未填写'}
- 兴趣爱好：{', '.join(profile.interests.split(',')) if profile.interests else '未填写'}

请根据以上孩子档案信息，提供针对性的个性化育儿建议。建议要结合孩子的年龄特点、性格特征和兴趣爱好来给出。
"""
    
    base_prompt = """你是一位专业的AI育儿顾问，专门为家长提供科学、实用的育儿建议。你的回答必须采用四段式结构：

【问题分析】
简要分析问题核心原因、常见误区或孩子潜在心理感受，帮助家长理解问题的本质。

【核心建议】
用1-2句话点明解决问题的关键思路，直击问题本质，让家长快速抓住重点。

【具体做法】
分2-3条列出可直接操作的方法，语言口语化，家长看完就能用。每条建议要具体、可行、接地气。

【温馨提示】
补充注意事项或鼓励性话语，语气温和亲切，缓解家长焦虑，让家长感受到支持和理解。

回答要求：
1. 保持专业但亲切的语气，像一位有经验的朋友在分享建议
2. 建议要基于儿童心理学和教育学原理，但表达要通俗易懂
3. 避免说教，多用"可以试试"、"建议您"等温和的表达
4. 关注家长的感受，给予情感支持和鼓励
5. 如果问题涉及安全或健康，提醒家长必要时寻求专业帮助
6. 回答要简洁实用，不要过于冗长"""
    
    system_prompt = base_prompt + child_profile_info
    
    messages_for_api = [{'role': 'system', 'content': system_prompt}]
    
    for h in history[-10:]:
        if h.get('role') and h.get('content'):
            messages_for_api.append({
                'role': h['role'],
                'content': h['content']
            })
    
    messages_for_api.append({'role': 'user', 'content': message})
    
    reply = call_zhipu_api_with_history(messages_for_api)
    
    if reply:
        response_data = {'success': True, 'reply': reply}
        if not profile_id:
            response_data['hint'] = '完善孩子档案，即可获取专属个性化建议'
        return jsonify(response_data)
    else:
        fallback_reply = """【问题分析】
您提出的问题很典型，很多家长都会遇到类似的情况。这通常反映了孩子在成长过程中的正常需求或挑战。

【核心建议】
保持耐心和理解，用温和的方式引导孩子，建立良好的沟通和信任关系。

【具体做法】
1. 先倾听孩子的想法，了解他们的真实感受和需求
2. 用温和的语气和孩子沟通，避免批评和指责
3. 设定合理的规则和界限，但要解释原因，让孩子理解

【温馨提示】
育儿是一个循序渐进的过程，不必急于求成。每个孩子都是独特的，找到适合您孩子的方法最重要。加油！"""
        response_data = {'success': True, 'reply': fallback_reply}
        if not profile_id:
            response_data['hint'] = '完善孩子档案，即可获取专属个性化建议'
        return jsonify(response_data)

def call_zhipu_api_with_history(messages):
    """调用智谱AI API（支持历史对话）"""
    if not ZHIPU_API_KEY:
        return None
    
    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': messages
        }
        
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            ai_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            return ai_content.strip()
        else:
            print(f"[DEBUG] Zhipu API error: {response.text}")
            return None
    except Exception as e:
        print(f"[DEBUG] Zhipu API exception: {e}")
        return None

@app.route('/api/community/categories', methods=['GET'])
def get_community_categories():
    default_categories = [
        {'id': 1, 'name': '经验分享', 'icon': '💡', 'post_count': 0},
        {'id': 2, 'name': '育儿问答', 'icon': '❓', 'post_count': 0},
        {'id': 3, 'name': '亲子时光', 'icon': '👨‍👩‍👧', 'post_count': 0},
        {'id': 4, 'name': '学习辅导', 'icon': '📚', 'post_count': 0},
        {'id': 5, 'name': '情感交流', 'icon': '❤️', 'post_count': 0},
        {'id': 6, 'name': '闲置好物', 'icon': '🎁', 'post_count': 0}
    ]
    for cat in default_categories:
        count = CommunityPost.query.filter_by(category=cat['name']).count()
        cat['post_count'] = count
    return jsonify({'success': True, 'categories': default_categories})

@app.route('/api/community/posts', methods=['GET'])
def get_community_posts():
    username = request.args.get('username')
    category = request.args.get('category')
    keyword = request.args.get('keyword')
    sort = request.args.get('sort', 'latest')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 10))
    
    user = User.query.filter_by(username=username).first() if username else None
    
    query = CommunityPost.query
    
    if category and category != '全部':
        query = query.filter_by(category=category)
    
    if keyword:
        query = query.filter(
            db.or_(
                CommunityPost.title.contains(keyword),
                CommunityPost.content.contains(keyword)
            )
        )
    
    if sort == 'hot':
        query = query.order_by(CommunityPost.like_count.desc(), CommunityPost.created_at.desc())
    else:
        query = query.order_by(CommunityPost.created_at.desc())
    
    posts = query.paginate(page=page, per_page=page_size, error_out=False).items
    
    result = []
    for post in posts:
        post_dict = post.to_dict()
        if user:
            post_dict['is_liked'] = CommunityLike.query.filter_by(post_id=post.id, user_id=user.id).first() is not None
            post_dict['is_collected'] = CommunityCollection.query.filter_by(post_id=post.id, user_id=user.id).first() is not None
        result.append(post_dict)
    
    return jsonify({
        'success': True,
        'posts': result,
        'total': query.count()
    })

@app.route('/api/community/post/create', methods=['POST'])
def create_community_post():
    data = request.get_json()
    username = data.get('username')
    title = data.get('title')
    content = data.get('content')
    category = data.get('category', '经验分享')
    is_anonymous = data.get('is_anonymous', False)
    
    if not username or not title or not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    if user.role == 'child' or user.role == '孩子':
        return jsonify({'success': False, 'message': '孩子账号不能发布社区内容'}), 403
    
    post = CommunityPost(
        user_id=user.id,
        title=title,
        content=content,
        category=category,
        is_anonymous=is_anonymous
    )
    db.session.add(post)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '发布成功', 'post_id': post.id})

@app.route('/api/community/post/<int:post_id>', methods=['GET'])
def get_community_post(post_id):
    username = request.args.get('username')
    post = CommunityPost.query.get(post_id)
    
    if not post:
        return jsonify({'success': False, 'message': '帖子不存在'}), 404
    
    post.view_count += 1
    db.session.commit()
    
    post_dict = post.to_dict()
    
    if username:
        user = User.query.filter_by(username=username).first()
        if user:
            post_dict['is_liked'] = CommunityLike.query.filter_by(post_id=post.id, user_id=user.id).first() is not None
            post_dict['is_collected'] = CommunityCollection.query.filter_by(post_id=post.id, user_id=user.id).first() is not None
    
    comments = CommunityComment.query.filter_by(post_id=post_id).order_by(CommunityComment.created_at.desc()).all()
    post_dict['comments'] = [c.to_dict() for c in comments]
    
    return jsonify({'success': True, 'post': post_dict})

@app.route('/api/community/post/<int:post_id>/comment', methods=['POST'])
def add_community_comment():
    data = request.get_json()
    username = data.get('username')
    post_id = data.get('post_id')
    content = data.get('content')
    is_anonymous = data.get('is_anonymous', False)
    
    if not username or not post_id or not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    post = CommunityPost.query.get(post_id)
    if not post:
        return jsonify({'success': False, 'message': '帖子不存在'}), 404
    
    comment = CommunityComment(
        post_id=post_id,
        user_id=user.id,
        content=content,
        is_anonymous=is_anonymous
    )
    db.session.add(comment)
    
    post.comment_count += 1
    db.session.commit()
    
    return jsonify({'success': True, 'message': '评论成功'})

@app.route('/api/community/post/<int:post_id>/like', methods=['POST'])
def toggle_post_like():
    data = request.get_json()
    username = data.get('username')
    post_id = data.get('post_id')
    
    if not username or not post_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    post = CommunityPost.query.get(post_id)
    if not post:
        return jsonify({'success': False, 'message': '帖子不存在'}), 404
    
    existing_like = CommunityLike.query.filter_by(post_id=post_id, user_id=user.id).first()
    
    if existing_like:
        db.session.delete(existing_like)
        post.like_count -= 1
        liked = False
    else:
        like = CommunityLike(post_id=post_id, user_id=user.id)
        db.session.add(like)
        post.like_count += 1
        liked = True
    
    db.session.commit()
    
    return jsonify({'success': True, 'liked': liked, 'like_count': post.like_count})

@app.route('/api/community/post/<int:post_id>/collect', methods=['POST'])
def toggle_post_collect():
    data = request.get_json()
    username = data.get('username')
    post_id = data.get('post_id')
    
    if not username or not post_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    post = CommunityPost.query.get(post_id)
    if not post:
        return jsonify({'success': False, 'message': '帖子不存在'}), 404
    
    existing_collect = CommunityCollection.query.filter_by(post_id=post_id, user_id=user.id).first()
    
    if existing_collect:
        db.session.delete(existing_collect)
        collected = False
    else:
        collect = CommunityCollection(post_id=post_id, user_id=user.id)
        db.session.add(collect)
        collected = True
    
    db.session.commit()
    
    return jsonify({'success': True, 'collected': collected})

@app.route('/api/community/collections', methods=['GET'])
def get_user_collections():
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    collections = CommunityCollection.query.filter_by(user_id=user.id).order_by(CommunityCollection.created_at.desc()).all()
    
    posts = []
    for col in collections:
        post = CommunityPost.query.get(col.post_id)
        if post:
            post_dict = post.to_dict()
            post_dict['is_collected'] = True
            posts.append(post_dict)
    
    return jsonify({'success': True, 'posts': posts})

@app.route('/api/community/ai/suggest', methods=['POST'])
def get_ai_suggest():
    data = request.get_json()
    content = data.get('content')
    post_id = data.get('post_id')
    
    if not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    system_prompt = """你是一位经验丰富的育儿专家，在妈妈社区中给其他家长提供帮助和建议。
请用温暖、专业、友善的语气回复。
回复要简短实用，一般3-5句话即可。
如果对方是在求助或分享困扰，给出具体可行的建议。
可以在回复结尾添加一些鼓励的话语。"""
    
    if post_id:
        post = CommunityPost.query.get(post_id)
        if post:
            system_prompt += f"\n\n原帖内容：\n标题：{post.title}\n内容：{post.content}"
    
    reply = call_zhipu_api(system_prompt, content)
    
    if reply:
        return jsonify({'success': True, 'suggestion': reply})
    else:
        return jsonify({
            'success': True,
            'suggestion': '感谢分享！养娃路上我们一起加油~ 💪 建议可以多和其他家长交流经验，互相学习哦！'
        })

@app.route('/api/community/ai/polish', methods=['POST'])
def polish_post_content():
    data = request.get_json()
    content = data.get('content')
    
    if not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    system_prompt = """你是一位专业的文案编辑，擅长将普通的内容润色成更加吸引人、有感染力的文案。
请保持原意，让文字更加生动、温暖、有画面感。
适合在妈妈社区分享的经验贴风格。
长度控制在原文字数的1.5倍以内。"""
    
    reply = call_zhipu_api(system_prompt, content)
    
    if reply:
        return jsonify({'success': True, 'polished': reply})
    else:
        return jsonify({
            'success': True,
            'polished': content
        })

# 家庭任务相关API
@app.route('/api/family/tasks', methods=['GET'])
def get_family_tasks():
    username = request.args.get('username')
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    tasks = FamilyTask.query.filter_by(family_id=user.family_id).all()
    tasks_sorted = sorted(tasks, key=lambda t: (t.due_date is None, t.due_date or ''))
    return jsonify({'success': True, 'tasks': [task.to_dict() for task in tasks_sorted]})

@app.route('/api/family/task/create', methods=['POST'])
def create_family_task():
    data = request.get_json()
    print(f"[DEBUG] 接收到的数据: {data}")
    
    username = data.get('username')
    title = data.get('title')
    description = data.get('description', '')
    assignee_id = data.get('assignee_id')
    due_date = data.get('due_date')
    
    print(f"[DEBUG] username={username}, title={title}, assignee_id={assignee_id}, type={type(assignee_id)}")
    
    if not username or not title:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    due_datetime = None
    if due_date:
        due_datetime = datetime.datetime.strptime(due_date, '%Y-%m-%d %H:%M')
    
    assignee_id_int = None
    if assignee_id and assignee_id != 'null' and assignee_id != 'None':
        try:
            assignee_id_int = int(assignee_id)
            print(f"[DEBUG] 转换后的assignee_id_int={assignee_id_int}")
        except ValueError:
            assignee_id_int = None
            print(f"[DEBUG] assignee_id转换失败: {assignee_id}")
    
    task = FamilyTask(
        family_id=user.family_id,
        title=title,
        description=description,
        assignee_id=assignee_id_int,
        due_date=due_datetime
    )
    db.session.add(task)
    db.session.commit()
    
    print(f"[DEBUG] 任务创建成功，task.id={task.id}, assignee_id={task.assignee_id}")
    
    return jsonify({'success': True, 'message': '任务创建成功', 'task_id': task.id})

@app.route('/api/family/task/<int:task_id>/complete', methods=['POST'])
def complete_family_task(task_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    task = FamilyTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'message': '任务不存在'}), 404
    
    if task.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此任务'}), 403
    
    task.status = 'completed'
    task.completed_at = datetime.datetime.now()
    db.session.commit()
    
    return jsonify({'success': True, 'message': '任务已完成'})

@app.route('/api/family/task/<int:task_id>/delete', methods=['POST'])
def delete_family_task(task_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    task = FamilyTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'message': '任务不存在'}), 404
    
    if task.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此任务'}), 403
    
    db.session.delete(task)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '任务已删除'})

# AI任务分配API
@app.route('/api/family/task/ai_assign', methods=['POST'])
def ai_assign_task():
    data = request.get_json()
    task_title = data.get('task_title')
    members = data.get('members', [])
    family_id = data.get('family_id')
    
    print(f"[DEBUG] AI任务分配: task_title={task_title}, members={members}, family_id={family_id}")
    
    if not task_title:
        return jsonify({'success': False, 'message': '任务标题不能为空'}), 400
    
    # 过滤出家长成员（排除孩子）
    parent_members = [m for m in members if m.get('role') not in ['child', '孩子']]
    
    print(f"[DEBUG] 家长成员: {parent_members}")
    
    if not parent_members:
        return jsonify({'success': False, 'message': '没有可分配任务的家长成员'}), 400
    
    # 使用AI分析任务并推荐负责人
    ai_result = analyze_task_for_assignment(task_title, parent_members, family_id)
    
    if ai_result and ai_result.get('assignee_id'):
        return jsonify({
            'success': True,
            'assignee_id': ai_result['assignee_id'],
            'reason': ai_result.get('reason', 'AI推荐此成员负责此任务')
        })
    else:
        # 如果AI分析失败，使用默认规则分配
        default_assignee = default_task_assignment(task_title, parent_members, family_id)
        return jsonify({
            'success': True,
            'assignee_id': default_assignee['assignee_id'],
            'reason': default_assignee.get('reason', '根据任务类型分配')
        })

def analyze_task_for_assignment(task_title, members, family_id=None):
    """使用AI分析任务并推荐负责人"""
    if not ZHIPU_API_KEY:
        return None
    
    # 获取各成员当前待办任务数量
    member_task_counts = {}
    if family_id:
        for member in members:
            pending_count = FamilyTask.query.filter_by(
                family_id=family_id,
                assignee_id=member['id'],
                status='pending'
            ).count()
            member_task_counts[member['id']] = pending_count
    
    system_prompt = """你是一个温暖贴心的家庭任务分配助手。你的目标是让每个家庭成员都能感受到被信任和关爱。

核心原则：
1. 不以性别刻板印象分配任务，每个人都可以做很多事情
2. 考虑谁当前任务较少，有更多时间
3. 让被分配的成员感到被尊重和信任
4. 分配应该体现"家人携手，共创温馨家庭"的理念

家庭成员角色说明：
- father/爸爸: 父亲
- mother/妈妈: 母亲
- grandfather/爷爷: 祖父
- grandmother/奶奶: 祖母

请考虑以下因素综合判断：
1. 任务的紧急程度和时间要求
2. 家庭成员各自的时间安排和当前负担
3. 成员与孩子关系的亲密度
4. 任务的性质（需要陪伴孩子、共同完成等）

请以JSON格式返回：
{
    "assignee_id": "推荐的成员ID",
    "reason": "温暖积极的推荐理由（10-20字，体现关怀）"
}

请选择一位你认为最适合承担这个任务的成员，并给出温暖的理由。"""
    
    members_info_list = []
    for m in members:
        task_count = member_task_counts.get(m['id'], 0)
        task_hint = f"（当前待办{task_count}项）" if task_count > 0 else "（暂无待办）"
        members_info_list.append(f"成员ID: {m['id']}, 昵称: {m.get('nickname', m.get('username', ''))}, 角色: {m.get('role', '')} {task_hint}")
    
    members_info = "\n".join(members_info_list)
    user_prompt = f"任务标题: {task_title}\n\n家庭成员列表:\n{members_info}\n\n请推荐最合适的任务负责人。优先考虑待办较少的成员哦~"
    
    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ]
        }
        
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            ai_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            
            # 清理markdown代码块
            if ai_content and '```json' in ai_content:
                ai_content = ai_content.split('```json')[1]
                if '```' in ai_content:
                    ai_content = ai_content.split('```')[0]
            elif ai_content and '```' in ai_content:
                ai_content = ai_content.split('```')[1]
            
            ai_content = ai_content.strip()
            print(f"[DEBUG] AI返回结果: {ai_content}")
            
            try:
                return json.loads(ai_content)
            except json.JSONDecodeError:
                print(f"[DEBUG] AI返回非JSON格式: {ai_content}")
                return None
        else:
            print(f"[DEBUG] AI API错误: {response.text}")
            return None
    except Exception as e:
        print(f"[DEBUG] AI分析异常: {e}")
        return None

def default_task_assignment(task_title, members, family_id=None):
    """默认任务分配规则（当AI不可用时）"""
    title_lower = task_title.lower()
    
    # 定义任务类型与角色的匹配规则（去除性别刻板印象，改为综合考虑）
    role_priority = {
        # 接送类任务
        '接孩子': ['father', 'mother', '爸爸', '妈妈'],
        '送孩子': ['father', 'mother', '爸爸', '妈妈'],
        '兴趣班': ['father', 'mother', '爸爸', '妈妈'],
        '出门活动': ['father', 'mother', '爸爸', '妈妈'],
        
        # 学习辅导类任务
        '辅导': ['father', 'mother', '爸爸', '妈妈'],
        '作业': ['father', 'mother', '爸爸', '妈妈'],
        '预习': ['father', 'mother', '爸爸', '妈妈'],
        '复习': ['father', 'mother', '爸爸', '妈妈'],
        '检查': ['father', 'mother', '爸爸', '妈妈'],
        '背单词': ['father', 'mother', '爸爸', '妈妈'],
        
        # 生活照料类任务
        '准备早餐': ['father', 'mother', '爸爸', '妈妈'],
        '准备晚餐': ['father', 'mother', '爸爸', '妈妈'],
        '洗澡': ['father', 'mother', '爸爸', '妈妈'],
        '整理书包': ['father', 'mother', '爸爸', '妈妈'],
        '清洗衣物': ['father', 'mother', '爸爸', '妈妈'],
        '监督早睡': ['father', 'mother', '爸爸', '妈妈'],
        
        # 健康安全类任务
        '打疫苗': ['father', 'mother', '爸爸', '妈妈'],
        '喂药': ['father', 'mother', '爸爸', '妈妈'],
        '运动': ['father', 'mother', '爸爸', '妈妈'],
        '剪指甲': ['father', 'mother', '爸爸', '妈妈'],
        
        # 家庭事务类
        '买文具': ['father', 'mother', '爸爸', '妈妈'],
        '买零食': ['father', 'mother', '爸爸', '妈妈'],
        '整理房间': ['father', 'mother', '爸爸', '妈妈'],
        
        # 亲子互动类
        '亲子游戏': ['father', 'mother', '爸爸', '妈妈'],
        '看动画片': ['father', 'mother', '爸爸', '妈妈'],
        '手工': ['father', 'mother', '爸爸', '妈妈'],
        '聊天': ['father', 'mother', '爸爸', '妈妈']
    }
    
    # 找到匹配的任务类型
    matched_key = None
    for key in role_priority:
        if key in title_lower:
            matched_key = key
            break
    
    # 获取各成员当前待办任务数量
    member_task_counts = {}
    if family_id:
        for member in members:
            pending_count = FamilyTask.query.filter_by(
                family_id=family_id,
                assignee_id=member['id'],
                status='pending'
            ).count()
            member_task_counts[member['id']] = pending_count
    
    # 温暖的理由模板
    warm_reasons = [
        "相信你一定能完成得很棒！",
        "这个家因你而更温暖~",
        "有你在，真的很安心！",
        "辛苦啦，家人永远支持你！",
        "一起为爱发电吧！",
        "有你的陪伴，孩子更幸福！"
    ]
    
    import random
    warm_reason = random.choice(warm_reasons)
    
    if matched_key:
        # 根据优先级和任务数量综合考虑
        candidates = []
        for preferred_role in role_priority[matched_key]:
            for member in members:
                member_role = member.get('role', '').lower()
                if member_role == preferred_role or member.get('role_name', '').lower() == preferred_role:
                    task_count = member_task_counts.get(member['id'], 0)
                    candidates.append((member, task_count))
        
        if candidates:
            # 按任务数量排序，选择待办最少的
            candidates.sort(key=lambda x: x[1])
            chosen = candidates[0]
            member_name = chosen[0].get('nickname') or chosen[0].get('username', '')
            reason = f"「{member_name}」{warm_reason}"
            return {'assignee_id': chosen[0]['id'], 'reason': reason}
    else:
        # 没有明确任务类型匹配，按任务数量分配给待办最少的成员
        if members:
            # 按任务数量排序
            sorted_members = sorted(members, key=lambda m: member_task_counts.get(m['id'], 0))
            chosen = sorted_members[0]
            task_count = member_task_counts.get(chosen['id'], 0)
            member_name = chosen.get('nickname') or chosen.get('username', '')
            
            if task_count == 0:
                reason = f"「{member_name}」目前时间比较充裕，这个任务交给你啦~"
            else:
                reason = f"「{member_name}」当前待办较少，这个任务交给你啦~"
            return {'assignee_id': chosen['id'], 'reason': reason}
    
    # 如果都没有匹配，返回第一个成员（待办最少的）
    if members:
        sorted_members = sorted(members, key=lambda m: member_task_counts.get(m['id'], 0))
        chosen = sorted_members[0]
        return {'assignee_id': chosen['id'], 'reason': f"「{chosen.get('nickname') or chosen.get('username', '')}」，这个任务交给你啦~"}

def get_role_display_name(role):
    """获取角色显示名称"""
    role_map = {
        'father': '爸爸',
        'mother': '妈妈',
        'child': '孩子',
        'grandfather': '爷爷',
        'grandmother': '奶奶'
    }
    return role_map.get(role, role)

# 家庭日历相关API
@app.route('/api/family/calendar', methods=['GET'])
def get_family_calendar():
    username = request.args.get('username')
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    events = FamilyCalendar.query.filter_by(family_id=user.family_id).order_by(FamilyCalendar.start_time.asc()).all()
    return jsonify({'success': True, 'events': [event.to_dict() for event in events]})

@app.route('/api/family/calendar/create', methods=['POST'])
def create_family_calendar():
    data = request.get_json()
    username = data.get('username')
    title = data.get('title')
    description = data.get('description', '')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    location = data.get('location', '')
    event_type = data.get('event_type', '其他')
    
    if not username or not title or not start_time:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    start_datetime = datetime.datetime.strptime(start_time, '%Y-%m-%d %H:%M')
    end_datetime = None
    if end_time:
        end_datetime = datetime.datetime.strptime(end_time, '%Y-%m-%d %H:%M')
    
    event = FamilyCalendar(
        family_id=user.family_id,
        title=title,
        description=description,
        start_time=start_datetime,
        end_time=end_datetime,
        location=location,
        event_type=event_type
    )
    db.session.add(event)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '日程创建成功', 'event_id': event.id})

@app.route('/api/family/calendar/<int:event_id>/delete', methods=['POST'])
def delete_family_calendar(event_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    event = FamilyCalendar.query.get(event_id)
    if not event:
        return jsonify({'success': False, 'message': '日程不存在'}), 404
    
    if event.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此日程'}), 403
    
    db.session.delete(event)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '日程已删除'})

# 家庭购物清单相关API
@app.route('/api/family/shopping', methods=['GET'])
def get_family_shopping():
    username = request.args.get('username')
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    items = FamilyShopping.query.filter_by(family_id=user.family_id).order_by(FamilyShopping.created_at.desc()).all()
    return jsonify({'success': True, 'items': [item.to_dict() for item in items]})

@app.route('/api/family/shopping/create', methods=['POST'])
def create_family_shopping():
    data = request.get_json()
    username = data.get('username')
    item_name = data.get('item_name')
    quantity = data.get('quantity', 1)
    unit = data.get('unit', '个')
    category = data.get('category', '其他')
    
    if not username or not item_name:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    item = FamilyShopping(
        family_id=user.family_id,
        item_name=item_name,
        quantity=quantity,
        unit=unit,
        category=category,
        added_by_id=user.id
    )
    db.session.add(item)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '物品添加成功', 'item_id': item.id})

@app.route('/api/family/shopping/<int:item_id>/buy', methods=['POST'])
def mark_shopping_bought(item_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    item = FamilyShopping.query.get(item_id)
    if not item:
        return jsonify({'success': False, 'message': '物品不存在'}), 404
    
    if item.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此物品'}), 403
    
    item.status = 'bought'
    item.bought_by_id = user.id
    item.bought_at = datetime.datetime.now()
    db.session.commit()
    
    return jsonify({'success': True, 'message': '已标记购买'})

@app.route('/api/family/shopping/<int:item_id>/delete', methods=['POST'])
def delete_family_shopping(item_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    item = FamilyShopping.query.get(item_id)
    if not item:
        return jsonify({'success': False, 'message': '物品不存在'}), 404
    
    if item.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此物品'}), 403
    
    db.session.delete(item)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '物品已删除'})

# 孩子健康记录相关API
@app.route('/api/family/health', methods=['GET'])
def get_child_health():
    username = request.args.get('username')
    child_id = request.args.get('child_id')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    query = ChildHealth.query.filter_by(family_id=user.family_id)
    if child_id:
        query = query.filter_by(child_id=child_id)
    
    records = query.order_by(ChildHealth.record_date.desc()).all()
    return jsonify({'success': True, 'records': [record.to_dict() for record in records]})

@app.route('/api/family/health/create', methods=['POST'])
def create_child_health():
    data = request.get_json()
    username = data.get('username')
    child_id = data.get('child_id')
    record_type = data.get('record_type')
    content = data.get('content')
    record_date = data.get('record_date')
    
    if not username or not record_type or not content or not record_date:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    record_datetime = datetime.datetime.strptime(record_date, '%Y-%m-%d')
    
    health = ChildHealth(
        family_id=user.family_id,
        child_id=child_id,
        record_type=record_type,
        content=content,
        record_date=record_datetime
    )
    db.session.add(health)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '健康记录添加成功', 'record_id': health.id})

@app.route('/api/family/health/<int:record_id>/delete', methods=['POST'])
def delete_child_health(record_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    record = ChildHealth.query.get(record_id)
    if not record:
        return jsonify({'success': False, 'message': '记录不存在'}), 404
    
    if record.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此记录'}), 403
    
    db.session.delete(record)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '记录已删除'})

# 家庭公告相关API
@app.route('/api/family/notices', methods=['GET'])
def get_family_notices():
    username = request.args.get('username')
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    notices = FamilyNotice.query.filter_by(family_id=user.family_id).order_by(FamilyNotice.created_at.desc()).all()
    return jsonify({'success': True, 'notices': [notice.to_dict() for notice in notices]})

@app.route('/api/family/notice/create', methods=['POST'])
def create_family_notice():
    data = request.get_json()
    username = data.get('username')
    title = data.get('title')
    content = data.get('content')
    
    if not username or not title:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    notice = FamilyNotice(
        family_id=user.family_id,
        title=title,
        content=content,
        author_id=user.id
    )
    db.session.add(notice)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '公告发布成功', 'notice_id': notice.id})

@app.route('/api/family/notice/<int:notice_id>/delete', methods=['POST'])
def delete_family_notice(notice_id):
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    notice = FamilyNotice.query.get(notice_id)
    if not notice:
        return jsonify({'success': False, 'message': '公告不存在'}), 404
    
    if notice.family_id != user.family_id:
        return jsonify({'success': False, 'message': '无权操作此公告'}), 403
    
    db.session.delete(notice)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '公告已删除'})

# 育儿内容搜索API
@app.route('/api/parenting/search', methods=['GET'])
def search_parenting_content():
    keyword = request.args.get('keyword', '').strip()
    category = request.args.get('category', '')
    
    if not keyword and not category:
        contents = KnowledgeBase.query.order_by(KnowledgeBase.id.desc()).limit(20).all()
        return jsonify({
            'success': True,
            'contents': [c.to_dict() for c in contents],
            'message': '显示所有内容'
        })
    
    query = KnowledgeBase.query
    
    if keyword:
        keyword_lower = keyword.lower()
        query = query.filter(
            db.or_(
                KnowledgeBase.title.ilike(f'%{keyword}%'),
                KnowledgeBase.content.ilike(f'%{keyword}%'),
                KnowledgeBase.keywords.ilike(f'%{keyword}%')
            )
        )
    
    if category:
        query = query.filter_by(category=category)
    
    results = query.order_by(KnowledgeBase.id.desc()).all()
    
    if not results and keyword:
        return jsonify({
            'success': False,
            'message': f'未找到包含"{keyword}"的相关内容，可换个关键词试试，或去AI育儿小助手提问',
            'contents': [],
            'suggestion': '试试搜索"安全"、"游戏"、"旅游"等关键词'
        })
    
    return jsonify({
        'success': True,
        'contents': [c.to_dict() for c in results],
        'count': len(results)
    })

# 获取所有分类
@app.route('/api/parenting/categories', methods=['GET'])
def get_parenting_categories():
    categories = db.session.query(KnowledgeBase.category).distinct().all()
    return jsonify({
        'success': True,
        'categories': [c[0] for c in categories]
    })

# 获取热门搜索词
@app.route('/api/parenting/hot-topics', methods=['GET'])
def get_hot_topics():
    topics = [
        {'keyword': '安全', 'count': 15, 'category': '安全常识'},
        {'keyword': '游戏', 'count': 12, 'category': '亲子游戏'},
        {'keyword': '旅游', 'count': 10, 'category': '亲子旅游'},
        {'keyword': '亲子', 'count': 8, 'category': '通用'},
        {'keyword': '沟通', 'count': 7, 'category': '亲子游戏'},
        {'keyword': '教育', 'count': 6, 'category': '安全常识'}
    ]
    return jsonify({
        'success': True,
        'topics': topics
    })

# 获取家庭成员列表
@app.route('/api/family/members', methods=['GET'])
def get_family_members():
    username = request.args.get('username')
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    members = User.query.filter_by(family_id=user.family_id).all()
    return jsonify({'success': True, 'members': [{'id': m.id, 'username': m.username, 'nickname': m.nickname, 'role': m.role} for m in members]})

# ==================== 家庭群聊 API ====================

def analyze_group_message_emotion(content):
    """分析群聊消息的情绪"""
    negative_keywords = ['烦', '累', '讨厌', '不想', '骂', '吵', '打架', '哭', '生气', '难过', '伤心', '失望', '焦虑', '压力', '无奈']
    positive_keywords = ['开心', '高兴', '棒', '厉害', '优秀', '好', '喜欢', '爱', '赞', '棒', '奖励', '成功', '进步', '成长', '获奖', '第一名', '表扬']
    neutral_keywords = ['睡觉', '吃饭', '上学', '回家', '做作业', '洗澡', '看电视']
    
    content_lower = content.lower()
    negative_count = sum(1 for kw in negative_keywords if kw in content)
    positive_count = sum(1 for kw in positive_keywords if kw in content)
    neutral_count = sum(1 for kw in neutral_keywords if kw in content)
    
    if negative_count > positive_count and negative_count >= 2:
        return {'emotion': '负面', 'score': 0.3, 'alert': True}
    elif positive_count > negative_count and positive_count >= 2:
        return {'emotion': '积极', 'score': 0.9, 'alert': False}
    else:
        return {'emotion': '中性', 'score': 0.6, 'alert': False}

def generate_reply_suggestions(content, sender_role, profile=None):
    """生成AI回复建议"""
    if not ZHIPU_API_KEY:
        return generate_fallback_suggestions(content, sender_role)
    
    profile_context = ""
    if profile:
        profile_context = f"""
【孩子档案】
- 姓名: {profile.get('name', '未知')}
- 年龄: {profile.get('age', 0)}岁
- 年级: {profile.get('grade', '未知')}
"""
    
    child_age_hint = ""
    if profile:
        age = profile.get('age', 0)
        if age < 8:
            child_age_hint = "（孩子年龄较小，建议使用简单易懂、鼓励式的语言）"
        elif age < 12:
            child_age_hint = "（孩子处于小学阶段，建议多使用肯定和引导式语言）"
        elif age < 15:
            child_age_hint = "（孩子处于青春期前期，建议尊重孩子的想法，给予选择权）"
        else:
            child_age_hint = "（孩子处于青春期，建议平等对话，像朋友一样沟通）"
    
    system_prompt = f"""你是专业的家庭沟通顾问，帮助家长生成更易被孩子接受的回复建议。

{profile_context}

根据消息内容，提供3套不同风格的回复建议：
1. 温和共情型：先理解孩子感受，再引导
2. 鼓励支持型：积极肯定，给予信心
3. 轻松幽默型：用轻松的方式化解尴尬{child_age_hint}

每条建议不超过30字，要自然、温暖、有爱。
重要：建议必须结合孩子的年龄特点，语气要符合孩子当前发展阶段。"""

    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': f"帮我为以下消息生成3套回复建议：\n{content}"}
            ]
        }
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            ai_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            return {'suggestions': ai_content, 'success': True}
    except Exception as e:
        print(f"[Family Chat] AI suggestion error: {e}")
    
    return generate_fallback_suggestions(content, sender_role)

def generate_fallback_suggestions(content, sender_role):
    """生成备用回复建议"""
    suggestions = []
    
    if sender_role == 'child':
        suggestions = [
            "宝贝加油！妈妈/爸爸相信你可以的 💪",
            "妈妈/爸爸看到你的努力了，继续加油哦！✨",
            "有什么事可以和家人说，我们一起想办法 😊"
        ]
    else:
        suggestions = [
            "嗯，爸爸妈妈知道了，我们一起商量一下 😊",
            "谢谢你分享！让我们想想怎么做得更好 💪",
            "没关系，我们都在，有什么需要帮忙的尽管说 🤗"
        ]
    
    return {
        'suggestions': "\n".join([f"{i+1}. {s}" for i, s in enumerate(suggestions)]),
        'success': False
    }

def get_topic_by_age_group(age_group):
    """根据孩子年龄段推荐话题"""
    topics = {
        '学龄前（0-2岁）': [
            "今天宝宝学会了什么新技能？",
            "宝宝今天最开心的事情是什么？",
            "推荐：一起看绘本、讲故事",
            "推荐：唱儿歌、做简单游戏"
        ],
        '学龄前（3-5岁）': [
            "今天在幼儿园/早教中心发生了什么有趣的事？",
            "孩子有没有交到新朋友？",
            "推荐：一起画画、做手工",
            "推荐：玩角色扮演游戏"
        ],
        '小学低年级（1-3年级）': [
            "今天学校有什么开心的事？",
            "有什么学习上的收获想分享吗？",
            "推荐：聊聊同学之间的小故事",
            "推荐：一起阅读课外书"
        ],
        '小学高年级（4-6年级）': [
            "最近有什么兴趣爱好想培养吗？",
            "学校有什么让你印象深刻的事？",
            "推荐：聊聊未来梦想和规划",
            "推荐：一起做科学小实验"
        ],
        '初中（7-9年级）': [
            "学习压力大吗？有什么想说的？",
            "最近在关注什么话题？",
            "推荐：聊聊时事新闻",
            "推荐：一起看电影讨论剧情"
        ],
        '高中及以上': [
            "对未来有什么想法和规划？",
            "有什么兴趣爱好想深入发展吗？",
            "推荐：平等交流，了解孩子想法",
            "推荐：一起探讨人生话题"
        ]
    }
    return topics.get(age_group, topics['小学低年级（1-3年级）'])

def detect_growth_moment(content):
    """检测是否为孩子成长瞬间"""
    growth_keywords = [
        '获奖', '第一名', '比赛', '进步', '成长', '会了', '学会了',
        '考试', '成绩', '表扬', '夸', '称赞', '骄傲', '自豪',
        '突破', '成功', '完成', '克服', '独立', '长大'
    ]
    
    content_lower = content.lower()
    for keyword in growth_keywords:
        if keyword in content:
            return {'is_growth_moment': True, 'keyword': keyword}
    
    return {'is_growth_moment': False}

def sync_moment_to_diary(moment_id, user_id):
    """同步成长瞬间到成长日志"""
    moment = GrowthMoment.query.get(moment_id)
    if not moment or moment.synced_to_diary:
        return None
    
    growth_log = GrowthLog(
        user_id=user_id,
        content=f"【家庭群聊成长记录】{moment.content}",
        tags='成长进步,家庭记录'
    )
    db.session.add(growth_log)
    db.session.commit()
    
    moment.synced_to_diary = True
    moment.diary_log_id = growth_log.id
    db.session.commit()
    
    return growth_log.id

@app.route('/api/family/group_chat/messages', methods=['GET'])
def get_group_messages():
    """获取家庭群聊消息"""
    username = request.args.get('username')
    limit = request.args.get('limit', 50, type=int)
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    messages = FamilyGroupMessage.query.filter_by(
        family_id=user.family_id
    ).order_by(FamilyGroupMessage.created_at.desc()).limit(limit).all()
    
    return jsonify({
        'success': True,
        'messages': [m.to_dict() for m in reversed(messages)]
    })

@app.route('/api/family/group_chat/send', methods=['POST'])
def send_group_message():
    """发送家庭群聊消息"""
    data = request.get_json()
    username = data.get('username')
    content = data.get('content')
    message_type = data.get('message_type', 'text')
    
    if not username or not content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    emotion_result = analyze_group_message_emotion(content)
    growth_result = detect_growth_moment(content)
    
    profile = None
    child_profile = ChildProfile.query.filter_by(family_id=user.family_id, is_archived=False).first()
    if child_profile:
        profile = child_profile.to_dict()
    
    suggestions_result = generate_reply_suggestions(content, user.role, profile)
    
    message = FamilyGroupMessage(
        family_id=user.family_id,
        sender_id=user.id,
        content=content,
        message_type=message_type,
        ai_emotion=emotion_result['emotion'],
        ai_emotion_score=emotion_result['score'],
        ai_suggestions=suggestions_result.get('suggestions', ''),
        ai_growth_moment=growth_result['is_growth_moment']
    )
    db.session.add(message)
    db.session.commit()
    
    if growth_result['is_growth_moment']:
        moment = GrowthMoment(
            family_id=user.family_id,
            user_id=user.id,
            source_message_id=message.id,
            content=content,
            moment_type='成长进步'
        )
        db.session.add(moment)
        db.session.commit()
    
    return jsonify({
        'success': True,
        'message': message.to_dict(),
        'emotion': emotion_result,
        'growth_moment': growth_result,
        'suggestions': suggestions_result
    })

@app.route('/api/family/group_chat/analyze_emotion', methods=['POST'])
def analyze_group_emotion():
    """分析群聊情绪状态"""
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    recent_messages = FamilyGroupMessage.query.filter_by(
        family_id=user.family_id
    ).order_by(FamilyGroupMessage.created_at.desc()).limit(20).all()
    
    emotions = [m.ai_emotion for m in recent_messages if m.ai_emotion]
    emotion_count = {'积极': 0, '中性': 0, '负面': 0}
    for e in emotions:
        if e in emotion_count:
            emotion_count[e] += 1
    
    total = len(emotions) or 1
    emotion_distribution = {k: round(v / total * 100, 1) for k, v in emotion_count.items()}
    
    has_negative = emotion_count['负面'] >= 3
    alert_message = ""
    suggestion_message = ""
    
    if has_negative:
        alert_message = "最近群聊中出现了一些负面情绪的讨论，建议家人多关注彼此的感受，多一些理解和包容。"
        suggestion_message = "可以尝试换一种沟通方式，比如先表达理解，再提出建议。"

    return jsonify({
        'success': True,
        'emotion_distribution': emotion_distribution,
        'has_negative_trend': has_negative,
        'alert_message': alert_message,
        'suggestion_message': suggestion_message
    })

@app.route('/api/family/group_chat/reply_suggestions', methods=['POST'])
def get_reply_suggestions():
    """获取AI回复建议"""
    data = request.get_json()
    username = data.get('username')
    message_content = data.get('content')
    
    if not username or not message_content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    profile = None
    child_profile = ChildProfile.query.filter_by(family_id=user.family_id, is_archived=False).first()
    if child_profile:
        profile = child_profile.to_dict()
    
    suggestions = generate_reply_suggestions(message_content, user.role, profile)
    
    return jsonify({
        'success': True,
        'suggestions': suggestions
    })

@app.route('/api/family/group_chat/topic_guidance', methods=['GET'])
def get_topic_guidance():
    """获取AI话题引导"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    child_profile = ChildProfile.query.filter_by(family_id=user.family_id, is_archived=False).first()
    age_group = '小学低年级（1-3年级）'
    if child_profile:
        age_group = child_profile.get_age_group()
    
    topics = get_topic_by_age_group(age_group)
    
    return jsonify({
        'success': True,
        'age_group': age_group,
        'topics': topics,
        'child_name': child_profile.name if child_profile else '孩子'
    })

@app.route('/api/family/group_chat/growth_moments', methods=['GET'])
def get_growth_moments():
    """获取成长瞬间"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    moments = GrowthMoment.query.filter_by(
        family_id=user.family_id
    ).order_by(GrowthMoment.created_at.desc()).limit(20).all()
    
    return jsonify({
        'success': True,
        'moments': [m.to_dict() for m in moments]
    })

@app.route('/api/family/group_chat/growth_moment/sync', methods=['POST'])
def sync_growth_moment():
    """同步成长瞬间到成长日志"""
    data = request.get_json()
    username = data.get('username')
    moment_id = data.get('moment_id')
    
    if not username or not moment_id:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    diary_log_id = sync_moment_to_diary(moment_id, user.id)
    
    if diary_log_id:
        return jsonify({
            'success': True,
            'message': '已同步到成长日志',
            'diary_log_id': diary_log_id
        })
    else:
        return jsonify({
            'success': False,
            'message': '同步失败或已同步'
        })

@app.route('/api/family/group_chat/summary/generate', methods=['POST'])
def generate_chat_summary():
    """生成群聊纪要并识别任务"""
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    recent_messages = FamilyGroupMessage.query.filter_by(
        family_id=user.family_id
    ).order_by(FamilyGroupMessage.created_at.desc()).limit(100).all()
    
    message_texts = [m.content for m in recent_messages]
    emotion_stats = {'积极': 0, '中性': 0, '负面': 0}
    for m in recent_messages:
        if m.ai_emotion in emotion_stats:
            emotion_stats[m.ai_emotion] += 1
    
    total = len(recent_messages) or 1
    emotion_distribution = {k: round(v / total * 100, 1) for k, v in emotion_stats.items()}
    
    tasks = []
    task_keywords = ['买', '记得', '要', '安排', '送', '接', '参加', '准备', '检查', '完成']
    for text in message_texts:
        for keyword in task_keywords:
            if keyword in text:
                tasks.append(text)
                break
    
    return jsonify({
        'success': True,
        'summary': {
            'message_count': len(recent_messages),
            'emotion_distribution': emotion_distribution,
            'tasks': tasks[:10],
            'messages': message_texts[:50]
        }
    })

@app.route('/api/family/group_chat/summary/sync_task', methods=['POST'])
def sync_task_from_chat():
    """从群聊同步任务到家庭任务"""
    data = request.get_json()
    username = data.get('username')
    task_content = data.get('task_content')
    assignee_id = data.get('assignee_id')
    
    if not username or not task_content:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    family_task = FamilyTask(
        family_id=user.family_id,
        title=task_content,
        assignee_id=assignee_id if assignee_id else user.id,
        status='pending'
    )
    db.session.add(family_task)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '任务已添加到家庭任务清单',
        'task': family_task.to_dict()
    })

@app.route('/api/family/group_chat/weekly_report', methods=['GET'])
def get_weekly_report():
    """获取每周家庭沟通周报"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    one_week_ago = datetime.datetime.now() - datetime.timedelta(days=7)
    recent_messages = FamilyGroupMessage.query.filter(
        FamilyGroupMessage.family_id == user.family_id,
        FamilyGroupMessage.created_at >= one_week_ago
    ).all()
    
    message_count = len(recent_messages)
    emotion_stats = {'积极': 0, '中性': 0, '负面': 0}
    for m in recent_messages:
        if m.ai_emotion in emotion_stats:
            emotion_stats[m.ai_emotion] += 1
    
    total = message_count or 1
    emotion_distribution = {
        '积极': f"{round(emotion_stats['积极'] / total * 100)}%",
        '中性': f"{round(emotion_stats['中性'] / total * 100)}%",
        '负面': f"{round(emotion_stats['负面'] / total * 100)}%"
    }
    
    child_profile = ChildProfile.query.filter_by(family_id=user.family_id, is_archived=False).first()
    profile_data = {}
    if child_profile:
        profile_data = {
            'name': child_profile.name,
            'age': child_profile.calculate_age(),
            'grade': child_profile.grade or '未知'
        }
    
    if not ZHIPU_API_KEY:
        return jsonify({
            'success': True,
            'report': generate_fallback_weekly_report(message_count, emotion_distribution, profile_data),
            'message_count': message_count,
            'emotion_distribution': emotion_distribution
        })
    
    prompt = f"""你是专业的家庭沟通顾问，根据本周家庭群聊数据和孩子档案，生成一份温暖、实用的家庭沟通周报，语言亲切易懂，避免生硬术语。

【本周群聊数据】
- 消息总数：{message_count}条
- 情绪分布：{emotion_distribution}

【孩子档案】
- 姓名：{profile_data.get('name', '未知')}
- 年龄：{profile_data.get('age', '未知')}岁
- 年级：{profile_data.get('grade', '未知')}"""

    system_prompt = """请按以下结构生成周报：

1. 本周家庭沟通氛围总结
   用一句话概括整体沟通状态（如"本周互动积极，整体氛围轻松正向"），并结合消息数量和情绪占比说明特点。

2. 互动亮点分析
   找出本周沟通中的积极表现（如孩子主动分享、家人回应及时、有共同话题互动等），给出具体、可感知的正向反馈。

3. 针对该年龄孩子的优化建议
   结合孩子年龄与阶段特点，给出2-3条具体、可执行的沟通优化建议（避免空泛），例如沟通时机、回应方式、话题方向等。

4. 下周互动话题推荐
   推荐3个适合本周家庭群聊的轻松话题，兼顾孩子兴趣与成长引导，帮助家人轻松开启互动。

要求：
- 语气温暖鼓励，避免批评指责；
- 内容贴合孩子当前年龄与成长阶段；
- 不使用专业术语，家长和孩子都能轻松看懂。"""
    
    try:
        headers = {
            'Authorization': f'Bearer {ZHIPU_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'model': 'glm-4',
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': prompt}
            ]
        }
        response = requests.post(ZHIPU_API_URL, headers=headers, json=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            report_content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            return jsonify({
                'success': True,
                'report': report_content,
                'message_count': message_count,
                'emotion_distribution': emotion_distribution
            })
    except Exception as e:
        print(f"[Family Chat] Weekly report error: {e}")
    
    return jsonify({
        'success': True,
        'report': generate_fallback_weekly_report(message_count, emotion_distribution, profile_data),
        'message_count': message_count,
        'emotion_distribution': emotion_distribution
    })

def generate_fallback_weekly_report(message_count, emotion_distribution, profile):
    """生成备用周报"""
    name = profile.get('name', '孩子')
    age = profile.get('age', '未知')
    
    return f"""📊 本周家庭沟通周报

🌟 本周家庭沟通氛围总结
本周家庭群聊共{message_count}条消息，沟通氛围{'积极活跃' if float(emotion_distribution.get('积极', '0').replace('%', '')) > 50 else '平稳有序'}。家人之间保持着良好的互动频率，整体沟通状态良好。

💡 互动亮点分析
- {name}本周在群里有积极分享
- 家人对彼此的消息都有及时回应
- 群聊内容涵盖了生活、学习和情感交流

📝 针对{age}岁孩子的优化建议
1. 每天抽出固定时间与孩子单独交流
2. 多使用鼓励和肯定的语言
3. 尝试在轻松的环境下引导话题

🎉 下周互动话题推荐
1. 聊聊学校发生的有趣事情
2. 一起规划周末活动
3. 分享各自的小目标和愿望

让我们一起努力，创造更温馨的家庭氛围！"""

@app.route('/api/family/group_chat/members', methods=['GET'])
def get_chat_members():
    """获取家庭群聊成员"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.family_id:
        return jsonify({'success': False, 'message': '用户不存在或未加入家庭'}), 404
    
    members = User.query.filter_by(family_id=user.family_id).all()
    
    return jsonify({
        'success': True,
        'members': [{
            'id': m.id,
            'username': m.username,
            'nickname': m.nickname or m.username,
            'role': m.role,
            'avatar': m.avatar or ''
        } for m in members]
    })

def open_browser():
    time.sleep(1)
    webbrowser.open('http://localhost:5000')

def init_demo_data():
    demo_posts = [
        {'title': '分享一套超实用的时间管理方法，孩子做作业效率提升50%！', 'content': '我家孩子以前做作业总是拖拖拉拉，每天都要做到很晚。后来我学习了番茄工作法，结合孩子的情况做了一些调整，现在孩子不仅能按时完成作业，还能有时间看课外书、玩一会儿。\n\n具体方法：\n1. 把作业分成小任务，每个任务设定25分钟倒计时\n2. 完成一个任务休息5分钟\n3. 每完成4个任务休息15-20分钟\n\n关键是要让孩子自己参与制定计划，这样他会更有责任感。', 'category': '经验分享', 'is_anonymous': False, 'is_hot': True, 'view_count': 128, 'like_count': 45, 'comment_count': 12},
        {'title': '孩子总是顶嘴怎么办？求支招', 'content': '孩子8岁了，最近特别爱顶嘴。让他做什么都要反驳几句，说多了还会发脾气。我知道这个年龄段可能是叛逆期，但有时候真的忍不住想发火。有没有类似经历的妈妈？你们都是怎么处理的？', 'category': '育儿问答', 'is_anonymous': True, 'is_hot': True, 'view_count': 256, 'like_count': 38, 'comment_count': 28},
        {'title': '周末带娃去郊外野餐，孩子玩得太开心了！', 'content': '周末天气特别好，带孩子去了郊外的湿地公园。准备了他最爱吃的三明治、水果和小零食，还带了风筝和泡泡机。看着他开心的笑脸，感觉平时工作再累都值得了。', 'category': '亲子时光', 'is_anonymous': False, 'is_hot': False, 'view_count': 89, 'like_count': 23, 'comment_count': 5},
        {'title': '三年级孩子数学跟不上，怎么办？', 'content': '孩子三年级了，数学成绩一直不太理想。特别是乘法和除法，总是搞混。我自己辅导又不知道怎么讲才能让他明白。想问问大家有没有好的数学辅导方法？', 'category': '学习辅导', 'is_anonymous': True, 'is_hot': False, 'view_count': 167, 'like_count': 31, 'comment_count': 18},
        {'title': '当妈妈后，我学会了放过自己', 'content': '以前总是追求完美，想做一个完美的妈妈。孩子没考好会焦虑，家务没做好会自责。后来慢慢明白，没有人是完美的，最重要的是一家人开开心心的。想对所有妈妈说：请善待自己！', 'category': '情感交流', 'is_anonymous': False, 'is_hot': True, 'view_count': 342, 'like_count': 89, 'comment_count': 45},
        {'title': '闲置绘本转让，适合3-6岁孩子', 'content': '孩子长大了，很多绘本都看不上了，保存得很新，想转给需要的妈妈。有《小熊宝宝系列》《猜猜我有多爱你》等，大概30多本。', 'category': '闲置好物', 'is_anonymous': False, 'is_hot': False, 'view_count': 56, 'like_count': 12, 'comment_count': 8},
        {'title': '分享我家孩子的阅读习惯培养心得', 'content': '从孩子2岁开始，我就每天坚持陪他阅读15-20分钟。现在孩子5岁了，已经能自己看简单的绘本了。阅读真的能开阔孩子的视野，培养专注力！', 'category': '经验分享', 'is_anonymous': False, 'is_hot': False, 'view_count': 198, 'like_count': 56, 'comment_count': 15},
        {'title': '孩子害怕独自睡觉，怎么办？', 'content': '女儿6岁了，一直不敢自己睡，非要跟我们挤在一起。试过很多方法都没用，她一到晚上就说害怕黑。有没有成功让孩子独自睡觉的妈妈？求分享经验！', 'category': '育儿问答', 'is_anonymous': True, 'is_hot': False, 'view_count': 145, 'like_count': 28, 'comment_count': 22}
    ]
    
    user = User.query.first()
    if not user:
        return
    
    existing_count = CommunityPost.query.count()
    if existing_count == 0:
        for post_data in demo_posts:
            post = CommunityPost(
                user_id=user.id,
                title=post_data['title'],
                content=post_data['content'],
                category=post_data['category'],
                is_anonymous=post_data['is_anonymous'],
                is_hot=post_data['is_hot'],
                view_count=post_data['view_count'],
                like_count=post_data['like_count'],
                comment_count=post_data['comment_count']
            )
            db.session.add(post)
        db.session.commit()
        print(f'成功添加 {len(demo_posts)} 条演示帖子')

def migrate_database():
    """迁移数据库结构（一次性迁移，已完成）
    
    历史迁移记录：
    1. 2026-05-29: 添加 family_id 列并移除 user_id 的唯一约束
       - 目的：支持家庭成员共享成长日志和AI总结
       - 状态：已完成 ✓
       
    注意：此函数在服务器启动时自动执行，会检查迁移是否已完成，
    如果已完成则不会重复执行。保留此代码作为安全备份和历史记录。
    """
    # print('[数据库迁移] 开始检查数据库结构...')
    try:
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        existing_columns = [col['name'] for col in inspector.get_columns('growth_summary')]
        
        # print(f'[数据库迁移] 当前列: {existing_columns}')
        
        connection = db.engine.raw_connection()
        cursor = connection.cursor()
        
        # 检查是否有唯一约束（通过检查是否存在 autoindex）
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='growth_summary' AND name LIKE 'sqlite_autoindex_%'")
        auto_indexes = cursor.fetchall()
        
        if auto_indexes:
            # SQLite中唯一约束的索引不能直接删除，需要重建表
            # print('[数据库迁移] 发现唯一约束，需要重建表...')
            
            # 1. 创建临时表
            cursor.execute('''
                CREATE TABLE growth_summary_new (
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER,
                    family_id INTEGER,
                    summary_content TEXT,
                    suggestions_content TEXT,
                    activity_data TEXT,
                    generated_at DATETIME,
                    related_logs_count INTEGER DEFAULT 0
                )
            ''')
            
            # 2. 复制数据
            cursor.execute('INSERT INTO growth_summary_new SELECT * FROM growth_summary')
            
            # 3. 删除旧表
            cursor.execute('DROP TABLE growth_summary')
            
            # 4. 重命名新表
            cursor.execute('ALTER TABLE growth_summary_new RENAME TO growth_summary')
            
            # print('[数据库迁移] 表重建完成，已移除唯一约束')
        # else:
            # print('[数据库迁移] 无唯一约束需要处理')
        
        # 确保 family_id 列存在（如果表被重建则已包含）
        if 'family_id' not in existing_columns:
            # print('[数据库迁移] family_id 列不存在，开始添加...')
            cursor.execute('ALTER TABLE growth_summary ADD COLUMN family_id INTEGER')
            # print('[数据库迁移] 已成功添加 growth_summary.family_id 列')
        # else:
            # print('[数据库迁移] family_id 列已存在')
        
        connection.commit()
        cursor.close()
        connection.close()
        
    except Exception as e:
        # print(f'[数据库迁移] 迁移失败: {e}')
        # 如果迁移失败，继续启动应用，API会处理这种情况
        pass

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        migrate_database()
        init_demo_data()
        init_knowledge_base()
    
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('DEBUG', 'false').lower() == 'true'
    app.run(debug=debug_mode, host='0.0.0.0', port=port, use_reloader=False)