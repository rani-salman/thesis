"""
Enhanced Pipeline Demo Script
Demonstrates the complete Arabic E-commerce Chatbot pipeline with detailed logging
and generates HTML report for presentation
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot

def run_pipeline_demo():
    """Run a complete multi-turn pipeline demonstration with enhanced 8-agent architecture"""
    print("🔬 Starting Enhanced Arabic E-commerce Chatbot Pipeline Demo (8-Agent Architecture)")
    print("=" * 80)
    
    # Initialize chatbot and enhanced logger
    chatbot = EnhancedArabicEcommerceChatbot()
    
    # Multi-turn conversation scenario
    conversation_turns = [
        {
            "message": "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار",
            "user_id": "demo_user_1",
            "description": "Initial product inquiry with specific requirements"
        },
        {
            "message": "هل يوجد بذاكرة 4 جيجا رام؟",
            "user_id": "demo_user_1", 
            "description": "Follow-up question asking for specific RAM requirement"
        },
        {
            "message": "أريد أرخص خيار متاح",
            "user_id": "demo_user_1",
            "description": "Price-focused refinement of search criteria"
        },
        {
            "message": "نعم هذا جيد، أريد شراءه",
            "user_id": "demo_user_1",
            "description": "Purchase intent confirmation"
        }
    ]
    
    print(f"📝 Multi-Turn Conversation Scenario:")
    for i, turn in enumerate(conversation_turns, 1):
        print(f"   Turn {i}: {turn['message']} ({turn['description']})")
    print("=" * 60)
    
    try:
        all_responses = []
        demo_logger = chatbot.demo_logger
        
        # Start conversation session
        demo_logger.start_conversation_turn(1, conversation_turns[0]["message"], conversation_turns[0]["user_id"])
        
        # Process each conversation turn
        for turn_num, turn_data in enumerate(conversation_turns, 1):
            test_message = turn_data["message"]
            user_id = turn_data["user_id"]
            
            print(f"\n🔄 CONVERSATION TURN {turn_num}")
            print(f"📝 Message: {test_message}")
            print(f"💭 Context: {turn_data['description']}")
            print("-" * 50)
            
            # Start new turn if not the first one
            if turn_num > 1:
                demo_logger.start_conversation_turn(turn_num, test_message, user_id)
            
            # Manually process pipeline steps with enhanced logging
            try:
                # Step 1: Intent Extraction
                intent = chatbot.nlp_manager.extract_intent(test_message)
                demo_logger.log_pipeline_step(
                    component_name="Intent Extractor",
                    function_description="Extract buyer purchase intent from Arabic message",
                    input_data={"user_message": test_message},
                    output_data=intent,
                    processing_notes="Analyzing Arabic text for product requirements using OpenAI GPT-4o mini",
                    thinking_process="Understanding customer intent: extracting Brand, Color, Price requirements from Arabic text."
                )
                
                # Step 2: Slot Extraction  
                slots = chatbot.nlp_manager.extract_slots(test_message)
                demo_logger.log_pipeline_step(
                    component_name="Slot Extractor", 
                    function_description="Extract specific product attributes from user message",
                    input_data={"user_message": test_message},
                    output_data=slots,
                    processing_notes="Identifying missing or additional product specifications",
                    thinking_process="Cross-checking with intent extraction to fill any missing slots."
                )
                
                # Combine slots
                combined_slots = {**intent, **slots}
                
                # Step 3: Language Translation
                translated_slots = chatbot.nlp_manager._translate_filters(combined_slots)
                demo_logger.log_pipeline_step(
                    component_name="Language Translator",
                    function_description="Translate Arabic filter values to English for database matching",
                    input_data={"arabic_filters": combined_slots},
                    output_data=translated_slots,
                    processing_notes="Converting Arabic brand names, colors, and price expressions to English",
                    thinking_process="Database contains English data. Mapping Arabic terms to English equivalents."
                )
                
                # Step 4: Product Matching
                products = chatbot.data_manager.filter_products(translated_slots)
                demo_logger.log_pipeline_step(
                    component_name="Product Matcher",
                    function_description="Filter product database using extracted requirements", 
                    input_data={"filter_criteria": translated_slots},
                    output_data={"products_found": len(products), "sample_products": products[:3]},
                    processing_notes="Searching through 2,517 products in mobile phone database",
                    thinking_process=f"Applied filters to find {len(products)} matching products from database."
                )
                
                # Step 5: Dialogue Planning
                action_plan = chatbot.nlp_manager.plan_dialogue_action(combined_slots, len(products), test_message)
                demo_logger.log_pipeline_step(
                    component_name="Dialogue Planner",
                    function_description="Decide next conversation action based on results",
                    input_data={
                        "current_slots": combined_slots,
                        "products_count": len(products),
                        "user_message": test_message
                    },
                    output_data=action_plan,
                    processing_notes="Choosing optimal conversation strategy: Show Products vs Ask Questions",
                    thinking_process=f"With {len(products)} products found, determining best action: {action_plan.get('action', 'N/A')}"
                )
                
                # Step 6: Response Generation
                final_response = chatbot._execute_action(action_plan, products, combined_slots)
                demo_logger.log_pipeline_step(
                    component_name="Response Generator",
                    function_description="Generate final Arabic response based on planned action",
                    input_data={
                        "action": action_plan.get("action"),
                        "products": products[:3],
                        "context": combined_slots
                    },
                    output_data={"generated_response": final_response["response"][:200] + "..."},
                    processing_notes="Creating natural Arabic sales conversation response",
                    thinking_process=f"Action: {action_plan.get('action')}. Generating contextual Arabic response."
                )
                
                # Log final response for this turn
                demo_logger.log_final_response(final_response)
                all_responses.append(final_response)
                
                print(f"🤖 Response: {final_response['response'][:100]}...")
                print(f"⚡ Action: {final_response.get('action', 'N/A')}")
                print(f"📱 Products Found: {len(final_response.get('products', []))}")
                
            except Exception as turn_error:
                print(f"❌ Error in turn {turn_num}: {turn_error}")
                error_response = {
                    "response": "عذراً، حدث خطأ في معالجة طلبك.",
                    "action": "error",
                    "products": [],
                    "slots": {},
                    "metadata": {"error": str(turn_error)}
                }
                demo_logger.log_final_response(error_response)
                all_responses.append(error_response)
            
            # Add a small delay between turns for realistic simulation
            import time
            time.sleep(0.5)
        
        # Generate summary and HTML report
        summary = demo_logger.finalize_session()
        html_file = demo_logger.generate_html_report()
        
        print(f"\n✅ Multi-Turn Pipeline Demo Complete!")
        print(f"📊 Summary:")
        print(f"   • Conversation Turns: {len(conversation_turns)}")
        print(f"   • Total Pipeline Steps: {summary.get('total_steps', 'N/A')}")
        print(f"   • Components Used: {summary.get('components_used', 'N/A')}")
        print(f"   • Final Products Found: {len(all_responses[-1].get('products', []))}")
        print(f"   • Final Action: {all_responses[-1].get('action', 'N/A')}")
        
        print(f"📁 Reports Generated:")
        print(f"   • Log File: {summary.get('log_file', 'N/A')}")
        print(f"   • HTML Report: {html_file}")
        
        # Show final response preview
        final_response = all_responses[-1]['response']
        print(f"\n🎯 Final Response Preview:")
        print(f"   {final_response[:150]}...")
        
        return {
            "log_file": summary.get('log_file'),
            "html_file": html_file,
            "summary": summary,
            "responses": all_responses,
            "conversation_turns": len(conversation_turns)
        }
        
    except Exception as e:
        print(f"❌ Error in pipeline demo: {e}")
        return None

def preview_html_report(html_file: str):
    """Preview the generated HTML report"""
    from pathlib import Path
    
    html_path = Path(html_file)
    if html_path.exists():
        print(f"\n🌐 HTML Report generated successfully!")
        print(f"📍 Location: {html_path}")
        print(f"💡 Open this file in your browser to view the complete pipeline evaluation")
        
        # Show file size
        size_kb = html_path.stat().st_size / 1024
        print(f"📊 File size: {size_kb:.1f} KB")
        
        return str(html_path)
    else:
        print(f"❌ HTML report not found at: {html_file}")
        return None

if __name__ == "__main__":
    # Run the pipeline demo
    results = run_pipeline_demo()
    
    if results:
        # Preview the HTML report
        preview_html_report(results['html_file'])
        
        print(f"\n🎬 Multi-Turn Demo Complete! You now have:")
        print(f"   1. Detailed pipeline logs showing {results['conversation_turns']} conversation turns")
        print(f"   2. Input/output tracking for each pipeline component across all turns")
        print(f"   3. Beautiful HTML report ready for presentation") 
        print(f"   4. Complete evaluation of conversational flow → Product refinement → Purchase intent")
