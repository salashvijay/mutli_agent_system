"""
Multi-Agent System for Claims Processing
Advanced architecture with agent communication, orchestration, and distributed processing.
Implements agent roles, inter-agent messaging, state management, and coordination.

Author: Vijaya Kumar Sala
"""

import asyncio
import json
import uuid
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
import logging
from abc import ABC, abstractmethod


# ==================== Logging Setup ====================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ==================== Data Models ====================

class AgentRole(str, Enum):
    """Agent roles in the system"""
    INTAKE = "intake"              # Initial claim intake
    VALIDATOR = "validator"        # Validate claim data
    ASSESSOR = "assessor"          # Assess claim value and risk
    AUTHORIZER = "authorizer"      # Authorize claim approval
    NOTIFIER = "notifier"          # Send notifications
    SUPERVISOR = "supervisor"      # Oversee and coordinate


class MessageType(str, Enum):
    """Types of inter-agent messages"""
    REQUEST = "request"
    RESPONSE = "response"
    ERROR = "error"
    STATUS = "status"
    COORDINATE = "coordinate"


@dataclass
class Message:
    """Inter-agent communication message"""
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sender: str = None
    recipient: str = None
    message_type: MessageType = MessageType.REQUEST
    content: Dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    reply_to: Optional[str] = None
    priority: int = 0  # Higher = more important
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


@dataclass
class ClaimData:
    """Claim information passed between agents"""
    claim_id: str
    customer_id: str
    amount: float
    claim_type: str
    status: str = "new"
    priority: int = 0
    validation_result: Optional[Dict] = None
    assessment_result: Optional[Dict] = None
    authorization: Optional[bool] = None
    notes: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return asdict(self)


# ==================== Agent Base Classes ====================

class Agent(ABC):
    """Base class for all agents"""
    
    def __init__(self, agent_id: str, role: AgentRole):
        """
        Initialize agent
        
        Args:
            agent_id: Unique agent identifier
            role: Role of the agent
        """
        self.agent_id = agent_id
        self.role = role
        self.message_queue: asyncio.Queue = asyncio.Queue()
        self.state: Dict = {}
        self.processed_messages: List[str] = []
        logger.info(f"Agent {agent_id} ({role.value}) initialized")
    
    @abstractmethod
    async def process(self, claim_data: ClaimData) -> ClaimData:
        """
        Process claim data (implemented by subclasses)
        
        Args:
            claim_data: Claim data to process
            
        Returns:
            Processed claim data
        """
        pass
    
    async def receive_message(self, message: Message) -> None:
        """
        Receive a message from another agent
        
        Args:
            message: Message to receive
        """
        await self.message_queue.put(message)
        logger.info(f"Agent {self.agent_id} received message from {message.sender}")
    
    async def send_message(self, recipient: str, content: Dict, 
                          message_type: MessageType = MessageType.REQUEST) -> Message:
        """
        Send message to another agent
        
        Args:
            recipient: Recipient agent ID
            content: Message content
            message_type: Type of message
            
        Returns:
            Sent message
        """
        message = Message(
            sender=self.agent_id,
            recipient=recipient,
            message_type=message_type,
            content=content
        )
        logger.info(f"Agent {self.agent_id} sending message to {recipient}")
        return message
    
    async def run(self) -> None:
        """Main agent loop"""
        while True:
            try:
                message = await asyncio.wait_for(
                    self.message_queue.get(), 
                    timeout=60
                )
                self.processed_messages.append(message.message_id)
            except asyncio.TimeoutError:
                logger.debug(f"Agent {self.agent_id} idle")
                continue
    
    def get_state(self) -> Dict:
        """Get agent state"""
        return {
            'agent_id': self.agent_id,
            'role': self.role.value,
            'processed_messages': len(self.processed_messages),
            'queue_size': self.message_queue.qsize()
        }


# ==================== Specific Agents ====================

class IntakeAgent(Agent):
    """Intake agent - receives and validates initial claims"""
    
    def __init__(self, agent_id: str = "intake-1"):
        super().__init__(agent_id, AgentRole.INTAKE)
    
    async def process(self, claim_data: ClaimData) -> ClaimData:
        """Process intake"""
        logger.info(f"Intake agent processing claim {claim_data.claim_id}")
        
        claim_data.notes.append(f"[INTAKE] Claim received at {datetime.now()}")
        claim_data.status = "intake_complete"
        
        return claim_data


class ValidationAgent(Agent):
    """Validation agent - validates claim data"""
    
    def __init__(self, agent_id: str = "validator-1"):
        super().__init__(agent_id, AgentRole.VALIDATOR)
    
    async def process(self, claim_data: ClaimData) -> ClaimData:
        """Validate claim"""
        logger.info(f"Validator agent validating claim {claim_data.claim_id}")
        
        # Simulate validation
        validation_result = {
            'data_complete': len(claim_data.claim_id) > 0,
            'amount_valid': 0 < claim_data.amount < 1000000,
            'customer_valid': len(claim_data.customer_id) > 0,
            'validation_timestamp': datetime.now().isoformat()
        }
        
        claim_data.validation_result = validation_result
        claim_data.status = "validated" if all(validation_result.values()) else "validation_failed"
        claim_data.notes.append(f"[VALIDATOR] Validation complete")
        
        return claim_data


class AssessmentAgent(Agent):
    """Assessment agent - assesses claim value and risk"""
    
    def __init__(self, agent_id: str = "assessor-1"):
        super().__init__(agent_id, AgentRole.ASSESSOR)
    
    async def process(self, claim_data: ClaimData) -> ClaimData:
        """Assess claim"""
        logger.info(f"Assessment agent assessing claim {claim_data.claim_id}")
        
        # Simulate risk assessment
        risk_score = min(claim_data.amount / 10000, 1.0)  # Normalized risk
        
        assessment_result = {
            'risk_score': float(risk_score),
            'recommended_review': risk_score > 0.7,
            'estimated_processing_time': 2 if risk_score < 0.5 else 5,
            'assessment_timestamp': datetime.now().isoformat()
        }
        
        claim_data.assessment_result = assessment_result
        claim_data.priority = int(risk_score * 10)
        claim_data.status = "assessed"
        claim_data.notes.append(f"[ASSESSOR] Risk score: {risk_score:.2f}")
        
        return claim_data


class AuthorizationAgent(Agent):
    """Authorization agent - authorizes claim approval"""
    
    def __init__(self, agent_id: str = "authorizer-1"):
        super().__init__(agent_id, AgentRole.AUTHORIZER)
    
    async def process(self, claim_data: ClaimData) -> ClaimData:
        """Authorize claim"""
        logger.info(f"Authorization agent processing claim {claim_data.claim_id}")
        
        # Simple authorization logic
        assessment = claim_data.assessment_result or {}
        validation = claim_data.validation_result or {}
        
        authorized = (
            validation.get('data_complete', False) and
            validation.get('amount_valid', False) and
            not assessment.get('recommended_review', True)
        )
        
        claim_data.authorization = authorized
        claim_data.status = "authorized" if authorized else "pending_review"
        claim_data.notes.append(f"[AUTHORIZER] Authorization: {'APPROVED' if authorized else 'PENDING'}")
        
        return claim_data


class NotificationAgent(Agent):
    """Notification agent - sends notifications"""
    
    def __init__(self, agent_id: str = "notifier-1"):
        super().__init__(agent_id, AgentRole.NOTIFIER)
    
    async def process(self, claim_data: ClaimData) -> ClaimData:
        """Send notifications"""
        logger.info(f"Notification agent processing claim {claim_data.claim_id}")
        
        notification = {
            'claim_id': claim_data.claim_id,
            'status': claim_data.status,
            'authorization': claim_data.authorization,
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"NOTIFICATION: {json.dumps(notification, indent=2)}")
        claim_data.notes.append(f"[NOTIFIER] Notification sent")
        
        return claim_data


# ==================== Agent Orchestrator ====================

class AgentOrchestrator:
    """Orchestrates multi-agent system"""
    
    def __init__(self):
        """Initialize orchestrator"""
        self.agents: Dict[str, Agent] = {}
        self.processed_claims: List[ClaimData] = []
        self.message_history: List[Message] = []
        logger.info("AgentOrchestrator initialized")
    
    def register_agent(self, agent: Agent) -> None:
        """Register an agent"""
        self.agents[agent.agent_id] = agent
        logger.info(f"Registered agent {agent.agent_id}")
    
    async def route_message(self, message: Message) -> None:
        """Route message to recipient"""
        if message.recipient in self.agents:
            await self.agents[message.recipient].receive_message(message)
            self.message_history.append(message)
    
    async def process_claim(self, claim_data: ClaimData) -> ClaimData:
        """
        Process claim through agent pipeline
        
        Args:
            claim_data: Claim to process
            
        Returns:
            Processed claim
        """
        logger.info(f"Starting claim processing: {claim_data.claim_id}")
        
        # Sequential agent processing (can be parallelized)
        agents_sequence = [
            self.agents.get('intake-1'),
            self.agents.get('validator-1'),
            self.agents.get('assessor-1'),
            self.agents.get('authorizer-1'),
            self.agents.get('notifier-1')
        ]
        
        for agent in agents_sequence:
            if agent:
                claim_data = await agent.process(claim_data)
                await asyncio.sleep(0.1)  # Simulate processing time
        
        self.processed_claims.append(claim_data)
        logger.info(f"Claim processing complete: {claim_data.claim_id}")
        
        return claim_data
    
    async def process_bulk_claims(self, claims: List[ClaimData]) -> List[ClaimData]:
        """
        Process multiple claims concurrently
        
        Args:
            claims: List of claims to process
            
        Returns:
            List of processed claims
        """
        logger.info(f"Processing {len(claims)} claims concurrently")
        
        tasks = [self.process_claim(claim) for claim in claims]
        results = await asyncio.gather(*tasks)
        
        return results
    
    def get_system_stats(self) -> Dict:
        """Get system statistics"""
        return {
            'total_agents': len(self.agents),
            'total_messages': len(self.message_history),
            'processed_claims': len(self.processed_claims),
            'agent_states': {
                agent_id: agent.get_state() 
                for agent_id, agent in self.agents.items()
            }
        }
    
    def get_claim_audit_trail(self, claim_id: str) -> List[str]:
        """Get audit trail for a claim"""
        for claim in self.processed_claims:
            if claim.claim_id == claim_id:
                return claim.notes
        return []


# ==================== Agent Pool ====================

class AgentPool:
    """Manages pool of agents for horizontal scaling"""
    
    def __init__(self, pool_size: int = 3):
        """
        Initialize agent pool
        
        Args:
            pool_size: Number of agents per type
        """
        self.pool_size = pool_size
        self.agents: Dict[AgentRole, List[Agent]] = {}
        self._initialize_pool()
    
    def _initialize_pool(self) -> None:
        """Initialize agent pools"""
        for role in AgentRole:
            self.agents[role] = []
            
            for i in range(self.pool_size):
                agent_id = f"{role.value}-{i+1}"
                
                if role == AgentRole.INTAKE:
                    agent = IntakeAgent(agent_id)
                elif role == AgentRole.VALIDATOR:
                    agent = ValidationAgent(agent_id)
                elif role == AgentRole.ASSESSOR:
                    agent = AssessmentAgent(agent_id)
                elif role == AgentRole.AUTHORIZER:
                    agent = AuthorizationAgent(agent_id)
                elif role == AgentRole.NOTIFIER:
                    agent = NotificationAgent(agent_id)
                else:
                    continue
                
                self.agents[role].append(agent)
    
    def get_available_agent(self, role: AgentRole) -> Optional[Agent]:
        """Get next available agent of a role"""
        agents = self.agents.get(role, [])
        if agents:
            # Simple round-robin or least-loaded selection
            return min(agents, key=lambda a: a.message_queue.qsize())
        return None
    
    def get_pool_stats(self) -> Dict:
        """Get pool statistics"""
        stats = {}
        for role, agents in self.agents.items():
            stats[role.value] = {
                'total': len(agents),
                'agents': [agent.get_state() for agent in agents]
            }
        return stats


# ==================== Example Usage ====================

async def main():
    """Run multi-agent system demo"""
    
    # Initialize orchestrator
    orchestrator = AgentOrchestrator()
    
    # Register agents
    orchestrator.register_agent(IntakeAgent("intake-1"))
    orchestrator.register_agent(ValidationAgent("validator-1"))
    orchestrator.register_agent(AssessmentAgent("assessor-1"))
    orchestrator.register_agent(AuthorizationAgent("authorizer-1"))
    orchestrator.register_agent(NotificationAgent("notifier-1"))
    
    # Create sample claims
    claims = [
        ClaimData(claim_id=f"CLM-{i:05d}", customer_id=f"CUST-{i}", amount=5000 + i*500)
        for i in range(3)
    ]
    
    # Process claims
    print("\n" + "="*80)
    print("MULTI-AGENT CLAIMS PROCESSING SYSTEM")
    print("="*80 + "\n")
    
    results = await orchestrator.process_claims(claims)
    
    # Display results
    for claim in results:
        print(f"\nClaim: {claim.claim_id}")
        print(f"Status: {claim.status}")
        print(f"Authorization: {claim.authorization}")
        print(f"Notes: {len(claim.notes)} entries")
    
    # System statistics
    print("\n" + "-"*80)
    print("SYSTEM STATISTICS")
    print("-"*80)
    stats = orchestrator.get_system_stats()
    print(json.dumps(stats, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
