export interface DictionaryEntry {
  word: string;
  rank: number;
}

/** Small, bundled dictionary. Rank is an approximate rank among weak guesses (1 = most common). */
const entries: Array<[string, number]> = [
  ["password", 1], ["123456", 2], ["123456789", 3], ["qwerty", 4], ["12345678", 5],
  ["111111", 6], ["123123", 7], ["abc123", 8], ["password1", 9], ["iloveyou", 10],
  ["admin", 12], ["welcome", 15], ["monkey", 18], ["dragon", 20], ["letmein", 22],
  ["football", 25], ["master", 30], ["sunshine", 35], ["princess", 40], ["login", 45],
  ["freedom", 55], ["hello", 60], ["whatever", 70], ["trustno1", 80], ["starwars", 90],
  ["passw0rd", 100], ["password123", 110], ["qwerty123", 120], ["zaq12wsx", 140],
  ["matkhau", 150], ["matkhau123", 170], ["anhyeuem", 200], ["yeuem", 250],
  ["vietnam", 300], ["hanoi", 350], ["saigon", 400], ["thanglong", 450],
  ["xin chao", 500], ["tiengviet", 550], ["viet nam", 600], ["nguyen", 650],
  ["minh", 700], ["ngoc", 750], ["thanh", 800], ["tam", 850], ["nam", 900],
  ["tình yêu", 950], ["mat khau", 1000], ["guest", 1200],
  ["computer", 1300], ["test", 1500], ["qazwsx", 1600],
  ["asdfgh", 1700], ["zxcvbn", 1800], ["qwertyuiop", 1900], ["1234567890", 2000],
  ["пароль", 2200], ["секрет", 2400], ["密码", 2600], ["爱你", 2800],
  ["bonjour", 3000], ["amour", 3200], ["familia", 3400], ["secreto", 3600],
  ["contraseña", 3800], ["ciao", 4000], ["hola", 4200], ["merhaba", 4400],
];

export const DICTIONARY: readonly DictionaryEntry[] = entries.map(([word, rank]) => ({ word, rank }));
export const DICTIONARY_RANK = new Map(DICTIONARY.map(({ word, rank }) => [word, rank]));
