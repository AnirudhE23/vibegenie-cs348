import type { CollectionOption } from '../types'

type Props = { collections: CollectionOption[]; value: string; onChange: (value: string) => void }

export function CollectionField({ collections, value, onChange }: Props) {
  return <label className="dialog-field">
    Collection
    <input required maxLength={500} list="collection-options" value={value}
      onChange={event => onChange(event.target.value)} placeholder="Choose or enter a collection" />
    <datalist id="collection-options">
      {collections.map(collection => <option key={collection.name} value={collection.name} />)}
    </datalist>
  </label>
}
