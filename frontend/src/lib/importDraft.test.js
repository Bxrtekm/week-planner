import { describe, expect, it } from 'vitest'
import {
  TOO_LARGE_MESSAGE,
  WRONG_TYPE_MESSAGE,
  classToForm,
  draftToForm,
  draftToPayload,
  draftWarnings,
  semesterIncomplete,
  validateImportFile,
  weekWarnings,
} from './importDraft.js'

const MB = 1024 * 1024

describe('validateImportFile', () => {
  it('odrzuca PDF komunikatem o formacie', () => {
    const file = { name: 'plan.pdf', type: 'application/pdf', size: 1000 }
    expect(validateImportFile(file)).toBe('Dozwolone formaty: JPG, PNG, WebP')
    expect(WRONG_TYPE_MESSAGE).toBe('Dozwolone formaty: JPG, PNG, WebP')
  })

  it('odrzuca zdjęcie większe niż 5 MB', () => {
    const file = { name: 'plan.png', type: 'image/png', size: 6 * MB }
    expect(validateImportFile(file)).toBe('Zdjęcie jest większe niż 5 MB')
    expect(TOO_LARGE_MESSAGE).toBe('Zdjęcie jest większe niż 5 MB')
  })

  it('przyjmuje PNG 1 MB, JPG i WebP', () => {
    expect(validateImportFile({ name: 'a.png', type: 'image/png', size: MB })).toBeNull()
    expect(validateImportFile({ name: 'a.jpg', type: 'image/jpeg', size: MB })).toBeNull()
    expect(validateImportFile({ name: 'a.webp', type: 'image/webp', size: MB })).toBeNull()
  })

  it('dokładnie 5 MB jest dozwolone', () => {
    expect(validateImportFile({ name: 'a.png', type: 'image/png', size: 5 * MB })).toBeNull()
  })

  it('bez typu MIME rozpoznaje format po rozszerzeniu', () => {
    expect(validateImportFile({ name: 'PLAN.JPEG', type: '', size: MB })).toBeNull()
    expect(validateImportFile({ name: 'plan.gif', type: '', size: MB })).toBe(
      WRONG_TYPE_MESSAGE,
    )
  })
})

const rawDraft = () => ({
  semester: { name: 'Semestr zimowy', start_date: '2026-10-01', end_date: '2027-01-31' },
  week_labels: [
    { week_start: '2026-09-28', label: 'A', uncertain: false },
    { week_start: '2026-10-07', label: 'B', uncertain: true },
  ],
  exceptions: [
    {
      date: '2026-11-11',
      kind: 'day_off',
      swap_weekday: null,
      swap_week_label: null,
      note: null,
      uncertain: false,
    },
    {
      date: 'jutro',
      kind: 'swap',
      swap_weekday: 4,
      swap_week_label: 'A',
      note: 'Zamiana',
      uncertain: true,
    },
  ],
  classes: [
    {
      subject: 'Algebra',
      form: 'lecture',
      weekday: 0,
      start_time: '08:00:00',
      end_time: '09:30:00',
      weeks: 'AB',
      room: '101',
      lecturer: null,
      uncertain: false,
    },
    {
      subject: null,
      form: 'wyklad',
      weekday: 9,
      start_time: 'ok. 8',
      end_time: '10:00:00',
      weeks: 'A',
      room: null,
      lecturer: 'dr Nowak',
      uncertain: true,
    },
  ],
  warnings: ['Zajęcia „bez nazwy”: przedmiot — brak wartości'],
})

describe('draftToForm', () => {
  it('godziny jako HH:MM, puste teksty jako "", błędne wartości wyliczeniowe jako null', () => {
    const form = draftToForm(rawDraft())
    expect(form.classes[0]).toEqual({
      subject: 'Algebra',
      form: 'lecture',
      weekday: 0,
      start_time: '08:00',
      end_time: '09:30',
      weeks: 'AB',
      room: '101',
      lecturer: '',
      uncertain: false,
    })
    expect(form.classes[1]).toMatchObject({
      subject: '',
      form: null,
      weekday: null,
      start_time: '',
      end_time: '10:00',
      uncertain: true,
    })
    expect(form.exceptions[1]).toMatchObject({ date: '', kind: 'swap', note: 'Zamiana' })
    expect(form.exceptions[0].note).toBe('')
    expect(form.warnings).toEqual(['Zajęcia „bez nazwy”: przedmiot — brak wartości'])
  })

  it('semestr bez dat i nazwy daje puste pola', () => {
    const form = draftToForm({
      ...rawDraft(),
      semester: { name: '', start_date: null, end_date: 'xx' },
    })
    expect(form.semester).toEqual({ name: '', start_date: '', end_date: '' })
  })
})

describe('classToForm', () => {
  it('zapis z formularza zajęć zdejmuje ⚠ i wraca do postaci edycji', () => {
    const payload = {
      subject: 'Fizyka',
      form: 'lab',
      weekday: 2,
      start_time: '12:15:00',
      end_time: '13:45:00',
      weeks: 'B',
      room: null,
      lecturer: null,
    }
    expect(classToForm(payload)).toEqual({
      ...payload,
      start_time: '12:15',
      end_time: '13:45',
      room: '',
      lecturer: '',
      uncertain: false,
    })
  })
})

describe('draftToPayload', () => {
  it('zamienia HH:MM na HH:MM:SS i puste pola na null, bez pól pomocniczych', () => {
    const payload = draftToPayload(draftToForm(rawDraft()))
    expect(payload).toEqual({
      semester: { name: 'Semestr zimowy', start_date: '2026-10-01', end_date: '2027-01-31' },
      week_labels: [
        { week_start: '2026-09-28', label: 'A' },
        { week_start: '2026-10-07', label: 'B' },
      ],
      exceptions: [
        {
          date: '2026-11-11',
          kind: 'day_off',
          swap_weekday: null,
          swap_week_label: null,
          note: null,
        },
        { date: null, kind: 'swap', swap_weekday: 4, swap_week_label: 'A', note: 'Zamiana' },
      ],
      classes: [
        {
          subject: 'Algebra',
          form: 'lecture',
          weekday: 0,
          start_time: '08:00:00',
          end_time: '09:30:00',
          weeks: 'AB',
          room: '101',
          lecturer: null,
        },
        {
          subject: null,
          form: null,
          weekday: null,
          start_time: null,
          end_time: '10:00:00',
          weeks: 'A',
          room: null,
          lecturer: 'dr Nowak',
        },
      ],
    })
  })

  it('przyjmuje też godziny HH:MM:SS i przycina teksty', () => {
    const payload = draftToPayload({
      semester: { name: '  Lato ', start_date: '2027-02-20', end_date: '' },
      week_labels: [],
      exceptions: [],
      classes: [
        {
          subject: ' Fizyka ',
          form: 'lab',
          weekday: 2,
          start_time: '12:15:00',
          end_time: '13:45',
          weeks: 'B',
          room: '   ',
          lecturer: null,
          uncertain: false,
        },
      ],
    })
    expect(payload.semester).toEqual({ name: 'Lato', start_date: '2027-02-20', end_date: null })
    expect(payload.classes[0]).toMatchObject({
      subject: 'Fizyka',
      start_time: '12:15:00',
      end_time: '13:45:00',
      room: null,
      lecturer: null,
    })
  })
})

describe('draftWarnings', () => {
  it('liczy pozycje oznaczone ⚠', () => {
    expect(draftWarnings(rawDraft())).toBe(3)
  })

  it('niepełny semestr też jest pozycją do sprawdzenia', () => {
    const draft = { ...rawDraft(), semester: { name: 'X', start_date: null, end_date: null } }
    expect(draftWarnings(draft)).toBe(4)
  })

  it('poprawny szkic bez ⚠ daje 0', () => {
    expect(
      draftWarnings({
        semester: { name: 'X', start_date: '2026-10-01', end_date: '2027-01-31' },
        week_labels: [],
        exceptions: [],
        classes: [{ subject: 'A', uncertain: false }],
      }),
    ).toBe(0)
  })
})

describe('semesterIncomplete', () => {
  it('brak nazwy, dat albo koniec przed początkiem', () => {
    const ok = { name: 'X', start_date: '2026-10-01', end_date: '2027-01-31' }
    expect(semesterIncomplete(ok)).toBe(false)
    expect(semesterIncomplete({ ...ok, name: '  ' })).toBe(true)
    expect(semesterIncomplete({ ...ok, end_date: '' })).toBe(true)
    expect(semesterIncomplete({ ...ok, end_date: '2026-09-01' })).toBe(true)
  })
})

describe('weekWarnings', () => {
  const semester = { name: 'X', start_date: '2026-10-01', end_date: '2027-01-31' }
  const week = (week_start, label = 'A') => ({ week_start, label, uncertain: false })

  it('poprawne tygodnie nie mają ⚠ (także tydzień z początkiem semestru)', () => {
    expect(weekWarnings([week('2026-09-28'), week('2027-01-25', 'B')], semester)).toEqual([
      false,
      false,
    ])
  })

  it('tydzień, który nie zaczyna się w poniedziałek', () => {
    expect(weekWarnings([week('2026-10-07')], semester)).toEqual([true])
  })

  it('tydzień poza semestrem', () => {
    expect(weekWarnings([week('2026-09-21'), week('2027-02-01')], semester)).toEqual([
      true,
      true,
    ])
  })

  it('ten sam tydzień kilka razy', () => {
    expect(weekWarnings([week('2026-10-05'), week('2026-10-05', 'B')], semester)).toEqual([
      true,
      true,
    ])
  })

  it('brak daty albo etykiety', () => {
    expect(weekWarnings([week(null), week('jutro'), week('2026-10-12', null)], semester)).toEqual(
      [true, true, true],
    )
  })

  it('bez dat semestru zakres nie jest sprawdzany', () => {
    expect(weekWarnings([week('2020-01-06')], { name: '', start_date: '', end_date: '' })).toEqual(
      [false],
    )
  })

  it('zależy od bieżącego stanu, a nie od flagi z odczytu', () => {
    expect(weekWarnings([{ ...week('2026-10-05'), uncertain: true }], semester)).toEqual([false])
  })

  it('draftWarnings liczy tygodnie z ⚠ wyliczone z bieżących dat semestru', () => {
    const draft = {
      semester: { ...semester, end_date: '2026-10-31' },
      week_labels: [week('2026-11-02'), week('2026-10-05')],
      exceptions: [],
      classes: [],
    }
    expect(draftWarnings(draft)).toBe(1)
  })
})
