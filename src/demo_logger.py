"""
Enhanced Demo Logger for Pipeline Evaluation
Captures detailed input/output and decision-making process for each component
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

class DemoLogger:
    """Enhanced logger for pipeline demonstration and evaluation"""
    
    def __init__(self, log_file_path: str = None):
        self.logs_dir = Path(__file__).parent.parent / "logs"
        self.logs_dir.mkdir(exist_ok=True)
        
        if log_file_path:
            self.log_file = Path(log_file_path)
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.log_file = self.logs_dir / f"pipeline_demo_{timestamp}.log"
        
        self.session_data = {
            "session_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "start_time": datetime.now().isoformat(),
            "conversation_turns": [],
            "pipeline_steps": [],
            "summary": {}
        }
        
        # Start the session
        self._init_session()
    
    def _init_session(self):
        """Initialize the demo session"""
        with open(self.log_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("🔬 ARABIC E-COMMERCE CHATBOT - PIPELINE EVALUATION\n")
            f.write("=" * 80 + "\n")
            f.write(f"Session ID: {self.session_data['session_id']}\n")
            f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
    
    def start_conversation_turn(self, turn_number: int, user_message: str, user_id: str):
        """Start a new conversation turn"""
        turn_data = {
            "turn_number": turn_number,
            "user_id": user_id,
            "user_message": user_message,
            "timestamp": datetime.now().isoformat(),
            "pipeline_steps": []
        }
        
        self.current_turn = turn_data
        self.session_data["conversation_turns"].append(turn_data)
        
        # Log to file
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(f"\n🔄 CONVERSATION TURN {turn_number}\n")
            f.write("=" * 60 + "\n")
            f.write(f"👤 USER MESSAGE: {user_message}\n")
            f.write(f"👤 User ID: {user_id}\n")
            f.write(f"🕐 Time: {datetime.now().strftime('%H:%M:%S')}\n")
            f.write("-" * 60 + "\n\n")
    
    def log_pipeline_step(self, component_name: str, function_description: str, 
                         input_data: Any, output_data: Any, 
                         processing_notes: str = "", thinking_process: str = ""):
        """Log a complete pipeline step with detailed information"""
        
        step_data = {
            "component_name": component_name,
            "function_description": function_description,
            "input_data": input_data,
            "output_data": output_data,
            "processing_notes": processing_notes,
            "thinking_process": thinking_process,
            "timestamp": datetime.now().isoformat()
        }
        
        if hasattr(self, 'current_turn'):
            self.current_turn["pipeline_steps"].append(step_data)
        
        self.session_data["pipeline_steps"].append(step_data)
        
        # Log to file with detailed formatting
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(f"🔧 PIPELINE STEP: {component_name.upper()}\n")
            f.write(f"📝 Function: {function_description}\n")
            if processing_notes:
                f.write(f"💡 Notes: {processing_notes}\n")
            if thinking_process:
                f.write(f"🧠 Thinking: {thinking_process}\n")
            f.write("-" * 40 + "\n")
            
            # Input section
            f.write("📥 INPUT:\n")
            f.write(self._format_data(input_data))
            f.write("\n")
            
            # Output section  
            f.write("📤 OUTPUT:\n")
            f.write(self._format_data(output_data))
            f.write("\n")
            f.write("-" * 40 + "\n\n")
    
    def log_final_response(self, response_data: Dict[str, Any]):
        """Log the final chatbot response"""
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write("🎯 FINAL CHATBOT RESPONSE\n")
            f.write("=" * 40 + "\n")
            f.write(f"🤖 Response: {response_data.get('response', '')}\n\n")
            f.write(f"⚡ Action Taken: {response_data.get('action', '')}\n")
            f.write(f"📱 Products Found: {len(response_data.get('products', []))}\n")
            
            if 'slots' in response_data:
                f.write(f"🔧 Extracted Slots: {self._format_data(response_data['slots'])}\n")
            
            if response_data.get('products'):
                f.write(f"\n📋 TOP MATCHING PRODUCTS:\n")
                for i, product in enumerate(response_data['products'][:3], 1):
                    brand = str(product.get('brand', 'Unknown')).title()
                    model = str(product.get('model', 'Unknown')).title()
                    price = product.get('price', 'N/A')
                    f.write(f"  {i}. {brand} {model} - ${price}\n")
            
            f.write("\n" + "=" * 80 + "\n")
    
    def finalize_session(self):
        """Finalize the demo session and generate summary"""
        self.session_data["end_time"] = datetime.now().isoformat()
        
        # Generate summary
        summary = {
            "total_turns": len(self.session_data["conversation_turns"]),
            "total_steps": len(self.session_data["pipeline_steps"]),
            "components_used": list(set([step["component_name"] for step in self.session_data["pipeline_steps"]])),
            "log_file": str(self.log_file)
        }
        
        self.session_data["summary"] = summary
        
        # Write summary to log file
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write("\n📊 PIPELINE EVALUATION SUMMARY\n")
            f.write("=" * 40 + "\n")
            f.write(f"Total Conversation Turns: {summary['total_turns']}\n")
            f.write(f"Total Pipeline Steps: {summary['total_steps']}\n")
            f.write(f"Components Used: {', '.join(summary['components_used'])}\n\n")
            
            f.write("🔄 Processing Flow:\n")
            for i, step in enumerate(self.session_data["pipeline_steps"], 1):
                f.write(f"  {i}. {step['component_name']} → {step['function_description']}\n")
            
            f.write("\n" + "=" * 80 + "\n")
        
        return summary
    
    def generate_html_report(self) -> str:
        """Generate a beautiful HTML report for demo presentation"""
        html_file = self.log_file.with_suffix('.html')
        
        html_content = self._create_html_template()
        
        with open(html_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return str(html_file)
    
    def _format_data(self, data: Any) -> str:
        """Format data for clean display"""
        # Convert enums to strings before JSON serialization
        from enum import Enum
        
        def convert_enums(obj):
            if isinstance(obj, Enum):
                return str(obj)
            elif isinstance(obj, dict):
                return {k: convert_enums(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_enums(item) for item in obj]
            return obj
        
        data = convert_enums(data)
        
        if isinstance(data, dict):
            return json.dumps(data, ensure_ascii=False, indent=2)
        elif isinstance(data, list):
            if len(data) <= 3:
                return json.dumps(data, ensure_ascii=False, indent=2)
            else:
                # Show first 3 items for large lists
                sample = data[:3]
                return json.dumps(sample, ensure_ascii=False, indent=2) + f"\n... and {len(data)-3} more items"
        else:
            return str(data)
    
    def _create_html_template(self) -> str:
        """Create the HTML template for the demo report"""
        return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Arabic E-commerce Chatbot - Pipeline Demo</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            line-height: 1.6;
            margin: 0;
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        
        .header {{
            background: linear-gradient(135deg, #2c3e50 0%, #34495e 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        
        .header h1 {{
            margin: 0 0 10px 0;
            font-size: 2.5rem;
        }}
        
        .header p {{
            margin: 0;
            opacity: 0.9;
            font-size: 1.1rem;
        }}
        
        .session-info {{
            background: #f8f9fa;
            padding: 20px;
            border-bottom: 1px solid #dee2e6;
        }}
        
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
        }}
        
        .info-card {{
            background: white;
            padding: 15px;
            border-radius: 8px;
            border-left: 4px solid #3498db;
        }}
        
        .conversation-turn {{
            margin: 30px;
            border: 1px solid #dee2e6;
            border-radius: 10px;
            overflow: hidden;
        }}
        
        .turn-header {{
            background: #3498db;
            color: white;
            padding: 15px 20px;
            font-weight: bold;
        }}
        
        .user-message {{
            background: #e3f2fd;
            padding: 20px;
            border-bottom: 1px solid #bee5eb;
        }}
        
        .pipeline-step {{
            margin: 20px;
            border: 1px solid #e9ecef;
            border-radius: 8px;
            overflow: hidden;
        }}
        
        .step-header {{
            background: #28a745;
            color: white;
            padding: 12px 15px;
            font-weight: bold;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        .step-content {{
            padding: 20px;
        }}
        
        .io-section {{
            margin: 15px 0;
        }}
        
        .io-label {{
            font-weight: bold;
            color: #495057;
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            gap: 5px;
        }}
        
        .io-content {{
            background: #f8f9fa;
            border: 1px solid #dee2e6;
            border-radius: 5px;
            padding: 15px;
            font-family: 'Courier New', monospace;
            white-space: pre-wrap;
            overflow-x: auto;
        }}
        
        .thinking {{
            background: #fff3cd;
            border: 1px solid #ffeaa7;
            border-radius: 5px;
            padding: 15px;
            margin: 10px 0;
        }}
        
        .summary {{
            background: #2c3e50;
            color: white;
            padding: 30px;
            text-align: center;
        }}
        
        .summary h3 {{
            margin: 0 0 20px 0;
        }}
        
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }}
        
        .summary-card {{
            background: rgba(255,255,255,0.1);
            padding: 15px;
            border-radius: 8px;
        }}
        
        .emoji {{
            font-size: 1.2em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🤖 Arabic E-commerce Chatbot</h1>
            <p>Pipeline Evaluation & Demo Report</p>
        </div>
        
        <div class="session-info">
            <h3>📊 Session Information</h3>
            <div class="info-grid">
                <div class="info-card">
                    <strong>Session ID:</strong><br>
                    {self.session_data['session_id']}
                </div>
                <div class="info-card">
                    <strong>Start Time:</strong><br>
                    {self.session_data['start_time']}
                </div>
                <div class="info-card">
                    <strong>Total Turns:</strong><br>
                    {len(self.session_data['conversation_turns'])}
                </div>
                <div class="info-card">
                    <strong>Pipeline Steps:</strong><br>
                    {len(self.session_data['pipeline_steps'])}
                </div>
            </div>
        </div>
        
        {self._generate_conversation_html()}
        
        {self._generate_summary_html()}
    </div>
</body>
</html>
"""
    
    def _generate_conversation_html(self) -> str:
        """Generate HTML for conversation turns"""
        html = ""
        
        for turn in self.session_data["conversation_turns"]:
            html += f"""
        <div class="conversation-turn">
            <div class="turn-header">
                🔄 Conversation Turn {turn['turn_number']}
            </div>
            
            <div class="user-message">
                <strong>👤 User Message:</strong><br>
                {turn['user_message']}
            </div>
            
            {self._generate_steps_html(turn['pipeline_steps'])}
        </div>
"""
        
        return html
    
    def _generate_steps_html(self, steps: List[Dict]) -> str:
        """Generate HTML for pipeline steps"""
        html = ""
        
        for i, step in enumerate(steps, 1):
            html += f"""
            <div class="pipeline-step">
                <div class="step-header">
                    🔧 Step {i}: {step['component_name']}
                </div>
                
                <div class="step-content">
                    <p><strong>Function:</strong> {step['function_description']}</p>
                    
                    {f'<p><strong>Notes:</strong> {step["processing_notes"]}</p>' if step.get('processing_notes') else ''}
                    
                    {f'<div class="thinking"><strong>🧠 Thinking Process:</strong><br>{step["thinking_process"]}</div>' if step.get('thinking_process') else ''}
                    
                    <div class="io-section">
                        <div class="io-label">
                            📥 Input Data:
                        </div>
                        <div class="io-content">{self._format_data(step['input_data'])}</div>
                    </div>
                    
                    <div class="io-section">
                        <div class="io-label">
                            📤 Output Data:
                        </div>
                        <div class="io-content">{self._format_data(step['output_data'])}</div>
                    </div>
                </div>
            </div>
"""
        
        return html
    
    def _generate_summary_html(self) -> str:
        """Generate HTML for the summary section"""
        components = list(set([step["component_name"] for step in self.session_data["pipeline_steps"]]))
        
        return f"""
        <div class="summary">
            <h3>📈 Pipeline Performance Summary</h3>
            <p>Complete evaluation of the Arabic E-commerce Chatbot pipeline components</p>
            
            <div class="summary-grid">
                <div class="summary-card">
                    <h4>🔄 Turns</h4>
                    <p>{len(self.session_data['conversation_turns'])}</p>
                </div>
                <div class="summary-card">
                    <h4>⚙️ Steps</h4>
                    <p>{len(self.session_data['pipeline_steps'])}</p>
                </div>
                <div class="summary-card">
                    <h4>🧩 Components</h4>
                    <p>{len(components)}</p>
                </div>
                <div class="summary-card">
                    <h4>✅ Status</h4>
                    <p>Complete</p>
                </div>
            </div>
            
            <div style="margin-top: 30px;">
                <h4>🧩 Pipeline Components Used:</h4>
                <p>{' → '.join(components)}</p>
            </div>
        </div>
"""
    
    # ===== Compatibility Methods for Enhanced Pipeline =====
    
    def start_conversation(self, user_message: str, user_id: str):
        """Compatibility method for start_conversation"""
        turn_number = len(self.session_data["conversation_turns"]) + 1
        self.start_conversation_turn(turn_number, user_message, user_id)
    
    def log_agent_step(self, agent_name: str, function_description: str, 
                       input_data: Dict[str, Any], output_data: Any = None, 
                       processing_notes: str = "", thinking_process: str = ""):
        """Log a pipeline step (compatibility with original interface)"""
        self.log_pipeline_step(
            component_name=agent_name,
            function_description=function_description,
            input_data=input_data,
            output_data=output_data,
            processing_notes=processing_notes,
            thinking_process=thinking_process
        )
    
    def update_last_step_output(self, output_data: Any):
        """Update the output of the last logged step"""
        if self.current_turn and self.current_turn["pipeline_steps"]:
            last_step = self.current_turn["pipeline_steps"][-1]
            last_step["output_data"] = output_data
            last_step["output_timestamp"] = datetime.now().isoformat()
    
    def log_pipeline_summary(self):
        """Generate and log pipeline summary"""
        return self.finalize_session()
    
    def generate_pipeline_summary(self):
        """Generate pipeline summary data"""
        total_turns = len(self.session_data["conversation_turns"])
        total_steps = sum(len(turn["pipeline_steps"]) for turn in self.session_data["conversation_turns"])
        components_used = set()
        
        for turn in self.session_data["conversation_turns"]:
            for step in turn["pipeline_steps"]:
                components_used.add(step["component_name"])
        
        return {
            "total_turns": total_turns,
            "total_steps": total_steps,
            "components_used": len(components_used),
            "session_id": self.session_data["session_id"],
            "log_file": str(self.log_file)
        }


# Global demo logger instance
demo_logger = DemoLogger()
