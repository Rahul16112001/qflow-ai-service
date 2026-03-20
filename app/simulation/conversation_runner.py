"""
Conversation Simulator

Validates full orchestrator flow with personas using SIMULATION bootstrap.

Flow:
1. Create orchestrator via simulation_bootstrap (food_seed + SimulationCatalogService)
2. Inject persona (preference profile)
3. Start task → slot_data → confirm → execute
4. Log result
5. Repeat 100 times per persona

Output: Behavior metrics per persona
Tests price spread, ranking variance, realistic distribution
"""

from dataclasses import dataclass
from typing import List, Dict
import time

from app.simulation.simulation_bootstrap import create_simulation_orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository
from app.core.decision.models import UserPreferenceProfile


@dataclass
class SimulationResult:
    """Single simulation run result."""
    
    persona_name: str
    run_number: int
    item_ordered: str
    suggestions_count: int
    selected_rank: int
    selected_shop_id: str
    selected_shop_name: str
    selected_price: float
    selected_rating: float
    selected_distance: float
    completed: bool
    steps: int
    execution_time_ms: float


class PersonaDefinition:
    """Persona definition with preference profile."""
    
    def __init__(self, name: str, profile: UserPreferenceProfile):
        self.name = name
        self.profile = profile


class ConversationSimulator:
    """Simulate user conversations with orchestrator."""
    
    def __init__(self):
        """Initialize simulator with simulation bootstrap."""
        self.orchestrator = create_simulation_orchestrator()
        self.results: List[SimulationResult] = []
    
    def run_simulation(
        self,
        persona: PersonaDefinition,
        run_number: int,
        item_name: str = "pizza"
    ) -> SimulationResult:
        """
        Run single conversation simulation.
        
        Args:
            persona: PersonaDefinition with profile
            run_number: Run number (for tracking)
            item_name: Item to order ("pizza" or "burger")
            
        Returns:
            SimulationResult with outcome
        """
        
        start_time = time.time()
        steps = 0
        
        try:
            # Create unique identity per run
            identity = UserIdentity(
                tenant_id="sim_food",
                user_id=f"persona_{persona.name.lower()}_{run_number}"
            )
            
            # STEP 1: Start task
            steps += 1
            self.orchestrator.handle_message(
                identity,
                intent="start_task",
                entities={
                    "domain": "food",
                    "profile": persona.profile  # ← Pass the object directly, not a dict!
                }
            )
            
            # STEP 2: Provide slot data with item
            steps += 1
            response = self.orchestrator.handle_message(
                identity,
                intent="slot_data",
                entities={
                    "task_type": "order",
                    "items": [{"name": item_name, "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
            
            # Extract suggestions
            suggestions = response.get("suggestions", [])
            suggestions_count = len(suggestions)
            
            if not suggestions:
                # No suggestions available
                return SimulationResult(
                    persona_name=persona.name,
                    run_number=run_number,
                    item_ordered=item_name,
                    suggestions_count=0,
                    selected_rank=0,
                    selected_shop_id="N/A",
                    selected_shop_name="N/A",
                    selected_price=0,
                    selected_rating=0,
                    selected_distance=0,
                    completed=False,
                    steps=steps,
                    execution_time_ms=(time.time() - start_time) * 1000
                )
            
            # STEP 3: Select rank #1 suggestion
            selected_suggestion = suggestions[0]
            selected_rank = 1
            selected_shop_id = selected_suggestion["shop_id"]
            selected_price = selected_suggestion["price"]
            selected_rating = selected_suggestion["rating"]
            selected_distance = selected_suggestion["distance_km"]
            selected_delivery = selected_suggestion["delivery_time"]
            selected_shop_name = selected_suggestion.get("shop_id", "Unknown")
            
            # STEP 4: Confirm order
            steps += 1
            confirm_response = self.orchestrator.handle_message(
                identity,
                intent="confirm",
                entities={}
            )
            
            if confirm_response.get("state") != "EXECUTING":
                # Confirm failed
                return SimulationResult(
                    persona_name=persona.name,
                    run_number=run_number,
                    item_ordered=item_name,
                    suggestions_count=suggestions_count,
                    selected_rank=selected_rank,
                    selected_shop_id=selected_shop_id,
                    selected_shop_name=selected_shop_name,
                    selected_price=selected_price,
                    selected_rating=selected_rating,
                    selected_distance=selected_distance,
                    completed=False,
                    steps=steps,
                    execution_time_ms=(time.time() - start_time) * 1000
                )
            
            # STEP 5: Simulate execution result (success)
            steps += 1
            mock_result = {
                "overall_success": True,
                "partial_success": False,
                "results": [{
                    "domain": "food",
                    "success": True,
                    "order_id": f"ORDER_{persona.name[:3].upper()}_{run_number}",
                    "eta": int(selected_delivery),
                    "delivery_mode": "delivery"
                }]
            }
            
            execution_response = self.orchestrator.handle_execution_result(
                identity,
                mock_result
            )
            
            completed = execution_response.get("state") == "IDLE"
            
            return SimulationResult(
                persona_name=persona.name,
                run_number=run_number,
                item_ordered=item_name,
                suggestions_count=suggestions_count,
                selected_rank=selected_rank,
                selected_shop_id=selected_shop_id,
                selected_shop_name=selected_shop_name,
                selected_price=selected_price,
                selected_rating=selected_rating,
                selected_distance=selected_distance,
                completed=completed,
                steps=steps,
                execution_time_ms=(time.time() - start_time) * 1000
            )
        
        except Exception as e:
            # Error during simulation
            return SimulationResult(
                persona_name=persona.name,
                run_number=run_number,
                item_ordered=item_name,
                suggestions_count=0,
                selected_rank=0,
                selected_shop_id="ERROR",
                selected_shop_name=f"Error: {str(e)[:20]}",
                selected_price=0,
                selected_rating=0,
                selected_distance=0,
                completed=False,
                steps=steps,
                execution_time_ms=(time.time() - start_time) * 1000
            )
    
    def run_persona_batch(
        self,
        persona: PersonaDefinition,
        runs: int = 100
    ) -> List[SimulationResult]:
        """
        Run multiple simulations for single persona.
        
        Args:
            persona: PersonaDefinition
            runs: Number of simulations (default 100)
            
        Returns:
            List of SimulationResult
        """
        
        print(f"\n{'='*70}")
        print(f"RUNNING {runs} SIMULATIONS FOR: {persona.name}")
        print(f"{'='*70}\n")
        
        batch_results = []
        
        for run_num in range(1, runs + 1):
            result = self.run_simulation(persona, run_num)
            batch_results.append(result)
            self.results.append(result)
            
            # Print progress every 10 runs
            if run_num % 10 == 0:
                print(f"  [{run_num:3d}/{runs}] {persona.name:<20} — "
                      f"✓ {result.selected_shop_name:<25} "
                      f"(₹{result.selected_price:.0f}, {result.selected_rating:.1f}★)")
        
        return batch_results
    
    def print_persona_summary(self, results: List[SimulationResult]):
        """Print summary for single persona."""
        
        if not results:
            return
        
        persona_name = results[0].persona_name
        completed_count = sum(1 for r in results if r.completed)
        completed_pct = (completed_count / len(results)) * 100
        
        # Shop selection frequency
        shop_selections = {}
        for result in results:
            if result.completed:
                shop_id = result.selected_shop_id
                shop_selections[shop_id] = shop_selections.get(shop_id, 0) + 1
        
        # Sort by frequency
        sorted_shops = sorted(shop_selections.items(), key=lambda x: x[1], reverse=True)
        
        # Stats
        completed_results = [r for r in results if r.completed]
        if completed_results:
            avg_price = sum(r.selected_price for r in completed_results) / len(completed_results)
            avg_rating = sum(r.selected_rating for r in completed_results) / len(completed_results)
            avg_distance = sum(r.selected_distance for r in completed_results) / len(completed_results)
            avg_steps = sum(r.steps for r in results) / len(results)
            avg_time_ms = sum(r.execution_time_ms for r in results) / len(results)
        else:
            avg_price = avg_rating = avg_distance = avg_steps = avg_time_ms = 0
        
        print(f"\n{'-'*70}")
        print(f"SUMMARY: {persona_name}")
        print(f"{'-'*70}\n")
        
        print(f"Completion Rate:      {completed_pct:.1f}% ({completed_count}/{len(results)})")
        print(f"Avg Price:            ₹{avg_price:.0f}")
        print(f"Avg Rating:           {avg_rating:.2f}★")
        print(f"Avg Distance:         {avg_distance:.1f}km")
        print(f"Avg Steps per Flow:   {avg_steps:.1f}")
        print(f"Avg Time per Flow:    {avg_time_ms:.1f}ms\n")
        
        print(f"Most Selected Shops:")
        for i, (shop_id, count) in enumerate(sorted_shops[:5], 1):
            pct = (count / completed_count * 100) if completed_count > 0 else 0
            # Find shop name from results
            shop_name = next(
                (r.selected_shop_name for r in results if r.selected_shop_id == shop_id),
                "Unknown"
            )
            print(f"  {i}. {shop_name:<25} — {count:3d} times ({pct:5.1f}%)")
        
        print()


def main():
    """Run full simulation suite."""
    
    print("\n" + "="*70)
    print("FOOD ORDERING CONVERSATION SIMULATOR")
    print("(Using Simulation Bootstrap with food_seed)")
    print("="*70)
    print("\nValidating orchestrator behavior with 5 personas × 100 runs = 500 total")
    
    # Create personas
    personas = [
        PersonaDefinition(
            "Price Sensitive",
            UserPreferenceProfile(price_sensitive=True)
        ),
        PersonaDefinition(
            "Fast Delivery",
            UserPreferenceProfile(prefers_fast_delivery=True)
        ),
        PersonaDefinition(
            "Rating Focused",
            UserPreferenceProfile(prefers_high_rating=True)
        ),
        PersonaDefinition(
            "Balanced",
            UserPreferenceProfile()
        ),
        PersonaDefinition(
            "No Preference",
            UserPreferenceProfile()
        ),
    ]
    
    # Run simulator
    simulator = ConversationSimulator()
    
    all_summaries = []
    
    for persona in personas:
        batch_results = simulator.run_persona_batch(persona, runs=100)
        simulator.print_persona_summary(batch_results)
        all_summaries.append((persona.name, batch_results))
    
    # Final comparison
    print("\n" + "="*70)
    print("CROSS-PERSONA COMPARISON")
    print("="*70 + "\n")
    
    print(f"{'Persona':<20} {'Completion':>12} {'Avg Price':>12} {'Avg Rating':>12} {'Avg Dist':>10}")
    print("-" * 70)
    
    for persona_name, results in all_summaries:
        completed_count = sum(1 for r in results if r.completed)
        completed_pct = (completed_count / len(results)) * 100
        
        completed_results = [r for r in results if r.completed]
        if completed_results:
            avg_price = sum(r.selected_price for r in completed_results) / len(completed_results)
            avg_rating = sum(r.selected_rating for r in completed_results) / len(completed_results)
            avg_distance = sum(r.selected_distance for r in completed_results) / len(completed_results)
        else:
            avg_price = avg_rating = avg_distance = 0
        
        print(f"{persona_name:<20} {completed_pct:>11.1f}% ₹{avg_price:>10.0f} "
              f"{avg_rating:>11.2f}★ {avg_distance:>9.1f}km")
    
    print("\n" + "="*70)
    print("VALIDATION COMPLETE")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()