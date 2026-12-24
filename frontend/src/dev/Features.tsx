import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ErrorText } from '../components/ErrorText'
import { FeatureSwitches } from '../components/FeatureSwitches'
import { getFeatures, setFeature } from '../services/api'
import { POLL_INTERVAL_MS } from './api'

const QUERY_KEY = ['features']

/** The same switches as in the phone page's settings, but only for this machine. */
export function Features() {
  const queryClient = useQueryClient()
  const features = useQuery({
    queryKey: QUERY_KEY,
    queryFn: getFeatures,
    refetchInterval: POLL_INTERVAL_MS,
  })
  const switchFeature = useMutation({
    mutationFn: setFeature,
    // A poll already under way would bring back the old state
    onMutate: () => queryClient.cancelQueries({ queryKey: QUERY_KEY }),
    onSuccess: (updated) => queryClient.setQueryData(QUERY_KEY, updated.features),
  })
  const warnings = switchFeature.data?.warnings ?? []

  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Features</h2>
        <a className="button" href="/remote.html" target="_blank">
          Open phone page
        </a>
      </div>
      {features.data && (
        <FeatureSwitches
          features={features.data}
          isSwitching={switchFeature.isPending}
          onSwitch={switchFeature.mutate}
        />
      )}
      <ErrorText
        errors={[
          features.error,
          switchFeature.error,
          ...warnings.map((warning) => new Error(warning)),
        ]}
      />
    </section>
  )
}
