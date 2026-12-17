export function RepoLink({ repository }: { repository: string }) {
  return <a href={`https://${repository}`}>{repository.replace(/^github\.com\//, '')}</a>
}
