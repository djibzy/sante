/** « Écrire à l'équipe » (services/comptes, routes/messages.py). */
export const SUJETS: Record<string, string> = {
  question: 'Une question',
  commande: 'Une commande',
  campagne: 'Une campagne ou le bénévolat',
  compte: 'Mon compte',
  probleme: 'Un problème sur le site',
  autre: 'Autre chose',
}
export interface MessageConversation { id: string, equipe: boolean, texte: string, efface: boolean, cree_le: string, auteur?: string }
export interface ConversationVue { id: string, sujet: string, cree_le: string, messages: MessageConversation[] }
export const quandMessage = (iso: string) => new Date(iso).toLocaleString('fr-FR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: 'Africa/Bamako' })
