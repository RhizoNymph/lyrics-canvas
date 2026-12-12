package dev.nymph.lyrics.app.rhyme.match

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import dev.nymph.lyrics.logic.rhyme.MatchChoice
import dev.nymph.lyrics.logic.rhyme.parseMatchChoice
import dev.nymph.lyrics.logic.rhyme.stored
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

/**
 * The Rhyme | Prefix (Sound | Spelling) choice, one per device for the rhyme sheet's single-anchor
 * view, the pattern columns and the word bank's rhymes-with view (each follows [choice], so a
 * change in one shows in all, like the order toggle).
 */
interface RhymeMatchStore {
    /** The chosen match; [MatchChoice.Rhyme] until one was chosen. */
    val choice: Flow<MatchChoice>

    suspend fun save(choice: MatchChoice)
}

/** [RhymeMatchStore] in Preferences DataStore (key `rhyme_match`, beside `rhyme_order`). */
class DataStoreRhymeMatchStore(private val store: DataStore<Preferences>) : RhymeMatchStore {
    override val choice: Flow<MatchChoice> = store.data.map { parseMatchChoice(it[KEY]) }.distinctUntilChanged()

    override suspend fun save(choice: MatchChoice) {
        store.edit { it[KEY] = choice.stored }
    }

    private companion object {
        val KEY = stringPreferencesKey("rhyme_match")
    }
}

/** A [RhymeMatchStore] for one process (tests, previews). */
class InMemoryRhymeMatchStore(initial: MatchChoice = MatchChoice.DEFAULT) : RhymeMatchStore {
    private val value = MutableStateFlow(initial)

    override val choice: Flow<MatchChoice> = value.asStateFlow()

    override suspend fun save(choice: MatchChoice) {
        value.value = choice
    }
}
