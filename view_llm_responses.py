# view_llm_responses.py - View logged LLM responses
from llm_response_log import llm_logger
import json
from datetime import datetime

def view_recent_responses(limit=5):
    """View the most recent LLM responses"""
    print(f"📋 Last {limit} LLM Responses:")
    print("=" * 60)
    
    responses = llm_logger.get_recent_responses(limit)
    
    if not responses:
        print("No responses found.")
        return
    
    for i, response in enumerate(responses, 1):
        print(f"\n🔍 Response #{i}")
        print(f"Time: {response['date_readable']}")
        print(f"Image: {response['image_info']['path']}")
        print(f"Size: {response['image_info']['size_bytes']} bytes")
        print(f"Status: {response['response']['status_code']}")
        print(f"Success: {'✅' if response['response']['success'] else '❌'}")
        
        if response['response']['success']:
            print(f"Objects Found: {response['response']['parsed_objects']}")
            print(f"Total Count: {response['response']['total_count']}")
            print(f"Raw Response: {response['response']['raw_response'][:100]}...")
        else:
            print(f"Error: {response['response']['error_message']}")
        
        if response['performance']['processing_time_seconds']:
            print(f"Processing Time: {response['performance']['processing_time_seconds']:.2f}s")
        
        print("-" * 40)

def view_today_responses():
    """View all responses from today"""
    today = datetime.now().strftime("%Y-%m-%d")
    print(f"📅 LLM Responses from {today}:")
    print("=" * 60)
    
    responses = llm_logger.get_responses_by_date(today)
    
    if not responses:
        print("No responses found for today.")
        return
    
    success_count = sum(1 for r in responses if r['response']['success'])
    fail_count = len(responses) - success_count
    
    print(f"Total requests today: {len(responses)}")
    print(f"Successful: {success_count}")
    print(f"Failed: {fail_count}")
    print(f"Success rate: {(success_count/len(responses)*100):.1f}%")
    
    print(f"\nDetailed responses:")
    for i, response in enumerate(responses, 1):
        print(f"{i}. {response['date_readable']} - "
              f"{'✅' if response['response']['success'] else '❌'} - "
              f"Objects: {response['response']['total_count']}")

def main():
    print("🤖 LLM Response Viewer")
    print("======================")
    
    while True:
        print("\nChoose an option:")
        print("1. View recent responses (last 5)")
        print("2. View today's responses")
        print("3. View summary")
        print("4. Exit")
        
        choice = input("\nEnter choice (1-4): ").strip()
        
        if choice == "1":
            view_recent_responses(5)
        elif choice == "2":
            view_today_responses()
        elif choice == "3":
            llm_logger.print_summary()
        elif choice == "4":
            print("👋 Goodbye!")
            break
        else:
            print("❌ Invalid choice. Please try again.")

if __name__ == "__main__":
    main()
