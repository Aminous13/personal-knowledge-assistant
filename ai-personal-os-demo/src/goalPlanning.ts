import type {Proposal,Task} from './domain'
export function proposalGoalId(proposal: Proposal,tasks: Task[]) {
  if(proposal.type==='新建')return proposal.goalId
  return tasks.find(task=>task.id===proposal.taskId)?.goalId ?? proposal.before?.goalId ?? proposal.goalId
}
export function proposalsForGoal(proposals: Proposal[],tasks: Task[],goalId='') {
  return goalId ? proposals.filter(proposal=>proposalGoalId(proposal,tasks)===goalId) : proposals
}
