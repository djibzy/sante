export interface ConseilResume {
  slug: string
  titre: string
  resume: string
  image: string | null
  publie_le: string | null
}
export interface ConseilDetail extends ConseilResume { corps: string, modifie_le: string }
export interface ConseilGestion extends ConseilDetail { id: string }
